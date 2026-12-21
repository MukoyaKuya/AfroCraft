import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from documents.models import DocumentReviewRequest
from users.models import User


def _valid_pdf_bytes():
    output = io.BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    writer.write(output)
    return output.getvalue()


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
    CLAMAV_FAIL_CLOSED=False,
)
class AIDocumentReviewViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ai_doc_user",
            email="ai-doc@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.other_user = User.objects.create_user(
            username="ai_doc_other",
            email="ai-doc-other@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

    def test_review_page_renders_for_authenticated_user(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("ai_document_review"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AI Document Review")

    @patch("documents.views.perform_document_review_task.delay")
    def test_upload_creates_review_request_and_queues_task(self, delay):
        self.client.force_login(self.user)
        upload = SimpleUploadedFile(
            "lease.pdf",
            _valid_pdf_bytes(),
            content_type="application/pdf",
        )

        response = self.client.post(reverse("ai_document_review"), {"document": upload})
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["status"], "initiated")
        review = DocumentReviewRequest.objects.get(id=payload["request_id"])
        self.assertEqual(review.user, self.user)
        delay.assert_called_once_with(review.id)

    def test_upload_rejects_unsupported_file_type(self):
        self.client.force_login(self.user)
        upload = SimpleUploadedFile(
            "payload.exe",
            b"not a document",
            content_type="application/octet-stream",
        )

        response = self.client.post(reverse("ai_document_review"), {"document": upload})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Unsupported file type", response.json()["error"])

    def test_status_is_limited_to_request_owner(self):
        review = DocumentReviewRequest.objects.create(
            user=self.user,
            uploaded_file=SimpleUploadedFile(
                "lease.pdf",
                _valid_pdf_bytes(),
                content_type="application/pdf",
            ),
        )
        self.client.force_login(self.other_user)

        response = self.client.get(reverse("ai_document_review_status", args=[review.id]))

        self.assertEqual(response.status_code, 404)

    def test_completed_status_includes_analysis(self):
        review = DocumentReviewRequest.objects.create(
            user=self.user,
            uploaded_file=SimpleUploadedFile(
                "lease.pdf",
                _valid_pdf_bytes(),
                content_type="application/pdf",
            ),
            status=DocumentReviewRequest.Status.COMPLETED,
            results={"summary": "Looks tidy."},
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("ai_document_review_status", args=[review.id]))
        payload = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(payload["analysis"], {"summary": "Looks tidy."})
