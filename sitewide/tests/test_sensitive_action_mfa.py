from allauth.mfa.models import Authenticator
from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from django.urls import reverse

from documents.models import Document
from documents.services import get_share_token_for_document
from security.models import AuditLog
from users.models import User


@override_settings(
    SENSITIVE_ACTION_MFA_REQUIRED=True,
    SENSITIVE_ACTION_REAUTH_REQUIRED=False,
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class SensitiveActionMFATests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="mfa_owner",
            email="mfa-owner@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.document = Document.objects.create(
            user=self.user,
            title="Sensitive contract",
            category=Document.Category.CONTRACT,
            file="secure_vault/test-contract.pdf",
        )
        self.document.file.save("test-contract.pdf", ContentFile(b"%PDF-1.4\n%%EOF"), save=True)

    def test_sensitive_document_action_requires_mfa_enrollment(self):
        self.client.force_login(self.user)

        response = self.client.post(reverse("document_share", args=[self.document.pk]), {})

        self.assertRedirects(response, reverse("mfa_index"), fetch_redirect_response=False)
        self.document.refresh_from_db()
        self.assertFalse(self.document.is_shared)
        self.assertFalse(
            AuditLog.objects.filter(
                resource_type="Document",
                resource_id=str(self.document.pk),
                details__event_type="document_share_link_created",
            ).exists()
        )

    def test_sensitive_document_action_allows_mfa_enrolled_user(self):
        Authenticator.objects.create(
            user=self.user,
            type=Authenticator.Type.TOTP,
            data={"secret": "not-used-by-enrollment-check"},
        )
        self.client.force_login(self.user)

        response = self.client.post(reverse("document_share", args=[self.document.pk]), {})

        self.assertEqual(response.status_code, 200)
        self.document.refresh_from_db()
        self.assertTrue(self.document.is_shared)
        self.assertIsNotNone(get_share_token_for_document(self.document))

    def test_account_settings_links_to_mfa_management(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("account_settings"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Two-Factor Authentication")
        self.assertContains(response, reverse("mfa_index"))


@override_settings(STAFF_MFA_REQUIRED=True)
class StaffMFAMiddlewareTests(TestCase):
    def setUp(self):
        self.staff_user = User.objects.create_superuser(
            username="mfa_admin",
            email="mfa-admin@example.com",
            password="StrongPass123!",
            is_email_verified=True,
        )

    def test_staff_admin_surface_requires_mfa_enrollment(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertRedirects(response, reverse("mfa_index"), fetch_redirect_response=False)

    def test_staff_admin_surface_allows_mfa_enrolled_user(self):
        Authenticator.objects.create(
            user=self.staff_user,
            type=Authenticator.Type.TOTP,
            data={"secret": "not-used-by-enrollment-check"},
        )
        self.client.force_login(self.staff_user)

        response = self.client.get(reverse("admin_dashboard"))

        self.assertEqual(response.status_code, 200)
