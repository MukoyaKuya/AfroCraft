from django.test import TestCase, override_settings
from django.urls import reverse

from users.models import User


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
)
class UserIdentityVerificationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser(
            username="verification_admin",
            email="admin@example.com",
            password="test-password",
        )
        self.client_user = User.objects.create_user(
            username="verified_client",
            email="client@example.com",
            password="test-password",
            role=User.Role.CLIENT,
        )

    def test_client_can_receive_verified_badge(self):
        self.assertFalse(self.client_user.has_verified_badge)

        self.client_user.is_identity_verified = True
        self.client_user.save(update_fields=["is_identity_verified"])

        self.assertTrue(self.client_user.has_verified_badge)
        self.assertEqual(self.client_user.verified_badge_color, "blue")

    def test_professional_verified_badge_is_orange(self):
        self.client_user.role = User.Role.CREATOR

        self.assertEqual(self.client_user.verified_badge_color, "orange")

    def test_user_admin_exposes_identity_verification_control(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("admin:users_user_change", args=[self.client_user.pk]),
            HTTP_HOST="127.0.0.1",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="is_identity_verified"')
        self.assertContains(response, "Display a verified checkmark")
        self.assertContains(response, "admin/css/user_changeform_v2.css")
