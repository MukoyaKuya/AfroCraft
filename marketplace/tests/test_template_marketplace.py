import io
from decimal import Decimal
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from pypdf import PdfWriter

from marketplace.models import DocumentTemplate, TemplatePurchase
from payments.providers.mpesa import MpesaService
from profiles.models import CreatorProfile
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
class TemplateMarketplacePageTests(TestCase):
    def setUp(self):
        user = User.objects.create_user(
            username="marketplace_creator",
            email="marketplace-creator@example.com",
            first_name="Amina",
            last_name="Ujuzi",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.author = CreatorProfile.objects.create(
            user=user,
            city=CreatorProfile.County.KISUMU,
            is_verified=True,
        )
        self.template = DocumentTemplate.objects.create(
            author=self.author,
            title="Employment Agreement",
            description="A practical employment agreement.",
            category=DocumentTemplate.Category.CONTRACT_DOC,
            template_file=SimpleUploadedFile(
                "employment-agreement.pdf",
                b"%PDF-1.4 marketplace test",
                content_type="application/pdf",
            ),
            price=Decimal("500.00"),
            is_approved=True,
            is_active=True,
        )
        self.buyer = User.objects.create_user(
            username="marketplace_client",
            email="marketplace-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

    def test_marketplace_detail_uses_creator_profile_city(self):
        response = self.client.get(reverse("template_detail", args=[self.template.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Verified creator")
        self.assertContains(response, "Kisumu")

    def test_marketplace_list_renders_approved_template(self):
        response = self.client.get(reverse("template_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.template.title)

    def test_client_library_only_shows_owned_templates(self):
        other_template = DocumentTemplate.objects.create(
            author=self.author,
            title="Other Agreement",
            description="A practical agreement.",
            category=DocumentTemplate.Category.CONTRACT_DOC,
            template_file=SimpleUploadedFile(
                "other-agreement.pdf",
                b"%PDF-1.4 marketplace test",
                content_type="application/pdf",
            ),
            price=Decimal("250.00"),
            is_approved=True,
            is_active=True,
        )
        other_client = User.objects.create_user(
            username="other_marketplace_client",
            email="other-marketplace-client@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        TemplatePurchase.objects.create(
            buyer=self.buyer,
            template=self.template,
            amount_paid=self.template.price,
            mpesa_reference="TEST-OWNED",
            status=TemplatePurchase.Status.COMPLETED,
        )
        TemplatePurchase.objects.create(
            buyer=other_client,
            template=other_template,
            amount_paid=other_template.price,
            mpesa_reference="TEST-OTHER",
            status=TemplatePurchase.Status.COMPLETED,
        )
        self.client.force_login(self.buyer)

        response = self.client.get(reverse("my_template_library"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.template.title)
        self.assertNotContains(response, other_template.title)

    def test_creator_can_submit_template_for_review(self):
        self.client.force_login(self.author.user)
        upload = SimpleUploadedFile(
            "nda-template.pdf",
            _valid_pdf_bytes(),
            content_type="application/pdf",
        )

        response = self.client.post(
            reverse("creator_asset_upload"),
            {
                "title": "NDA Template",
                "description": "A template for non-disclosure agreements.",
                "category": DocumentTemplate.Category.CONTRACT_DOC,
                "price": "100",
                "template_file": upload,
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        created = DocumentTemplate.objects.get(title="NDA Template")
        self.assertEqual(created.author, self.author)
        self.assertFalse(created.is_approved)

    @override_settings(DEBUG=True)
    def test_local_purchase_uses_development_mpesa_simulator(self):
        self.client.force_login(self.buyer)

        response = self.client.post(
            reverse("template_purchase", args=[self.template.pk]),
            {"phone_number": "0712345678"},
            follow=True,
        )

        purchase = TemplatePurchase.objects.get(buyer=self.buyer, template=self.template)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(purchase.mpesa_reference.startswith("DEV-"))
        self.assertContains(response, "Development payment simulated successfully")

    @override_settings(DEBUG=False)
    def test_production_mpesa_requires_real_credentials(self):
        with patch.dict(
            "os.environ",
            {
                "MPESA_CONSUMER_KEY": "",
                "MPESA_CONSUMER_SECRET": "",
                "MPESA_PASSKEY": "",
                "MPESA_CALLBACK_URL": "",
                "MPESA_MOCK_ENABLED": "True",
            },
        ), self.assertRaisesRegex(ValueError, "Missing required M-Pesa credentials"):
            MpesaService()
