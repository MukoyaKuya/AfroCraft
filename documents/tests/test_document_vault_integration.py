"""
End-to-end integration tests for the document vault lifecycle & audit logging workflow.
Covers:
- Uploading a document (with best-effort ClamAV antivirus scanning & PDF validation)
- Renaming document title
- Generating a time-limited share token and secondary user shared download
- Deleting document and revoking share token
- Verifying security audit logs generated at each step
"""

import io
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from documents.models import Document
from documents.services import get_share_token_for_document
from security.models import AuditLog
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
class DocumentVaultIntegrationTests(TestCase):
    """
    Full end-to-end integration test suite for document vault management and sharing.
    """

    def setUp(self):
        self.owner_user = User.objects.create_user(
            username="vault_owner",
            email="vault-owner@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.secondary_user = User.objects.create_user(
            username="vault_guest",
            email="vault-guest@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

    @patch("documents.tasks.process_vault_document.delay")
    def test_document_vault_lifecycle_and_audit(self, mock_process_ai):
        """
        Executes the full document vault lifecycle: upload -> rename -> share -> download -> delete -> audit check.
        """
        # ── Step 1: Owner uploads a document ──────────────────────────────────
        self.client.force_login(self.owner_user)
        upload_url = reverse("document_upload")

        pdf_file = SimpleUploadedFile(
            name="confidential_contract.pdf",
            content=_valid_pdf_bytes(),
            content_type="application/pdf",
        )

        response = self.client.post(upload_url, {
            "title": "Confidential Contract",
            "category": Document.Category.CONTRACT,
            "description": "Initial draft of commercial agreement.",
            "file": pdf_file,
        })

        self.assertRedirects(response, reverse("document_list"))
        self.assertEqual(Document.objects.count(), 1)
        doc = Document.objects.first()
        self.assertEqual(doc.title, "Confidential Contract")
        self.assertEqual(doc.user, self.owner_user)

        # Verify audit log generated for upload
        audit_logs = AuditLog.objects.filter(action="security_event", user=self.owner_user)
        upload_logs = [log for log in audit_logs if log.details.get("event_type") == "document_uploaded"]
        self.assertTrue(len(upload_logs) >= 1)

        # ── Step 2: Owner renames document ────────────────────────────────────
        rename_url = reverse("document_rename", args=[doc.id])
        response = self.client.post(rename_url, {
            "title": "Amended Commercial Contract",
        })

        self.assertRedirects(response, reverse("document_detail", args=[doc.id]))
        doc.refresh_from_db()
        self.assertEqual(doc.title, "Amended Commercial Contract")

        # Verify audit log generated for rename
        rename_logs = [
            log for log in AuditLog.objects.filter(action="security_event")
            if log.details.get("event_type") == "document_renamed"
        ]
        self.assertTrue(len(rename_logs) >= 1)

        # ── Step 3: Owner generates share token & secondary user downloads ────
        share_url = reverse("document_share", args=[doc.id])
        response = self.client.post(share_url, {})

        self.assertEqual(response.status_code, 200)
        json_data = response.json()
        self.assertIn("share_url", json_data)

        doc.refresh_from_db()
        self.assertTrue(doc.is_shared)

        # Retrieve share token
        token = get_share_token_for_document(doc)
        self.assertIsNotNone(token)

        # Secondary user accesses shared download URL
        self.client.force_login(self.secondary_user)
        download_url = reverse("document_shared_download", args=[token])
        response = self.client.get(download_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get("Content-Type"), "application/pdf")

        # ── Step 4: Owner deletes document & revokes share link ───────────────
        self.client.force_login(self.owner_user)
        delete_url = reverse("document_delete", args=[doc.id])
        response = self.client.post(delete_url, {"confirm": "on"})

        self.assertRedirects(response, reverse("document_list"))
        self.assertEqual(Document.objects.count(), 0)

        # Verify audit log generated for delete
        delete_logs = [
            log for log in AuditLog.objects.filter(action="security_event")
            if log.details.get("event_type") == "document_deleted"
        ]
        self.assertTrue(len(delete_logs) >= 1)

        # Verify secondary user can no longer access shared download URL
        self.client.force_login(self.secondary_user)
        response = self.client.get(download_url)
        self.assertEqual(response.status_code, 410)
