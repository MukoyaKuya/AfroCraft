from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from users.models import User


class PasswordResetTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="testreset",
            email="reset@example.com",
            password="StrongPassword123!"
        )
        self.uidb64 = urlsafe_base64_encode(force_bytes(self.user.pk))
        self.token = default_token_generator.make_token(self.user)

    def test_weak_password_reset_fails_validation(self):
        # We test resetting to a password that fails Django's password validators
        response = self.client.post(
            reverse("password_reset_confirm", kwargs={"uidb64": self.uidb64, "token": self.token}),
            data={
                "password": "123",
                "password2": "123",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "auth/password_reset_confirm.html")
        self.assertIn("error", response.context)
        self.assertTrue(len(response.context["error"]) > 0)

    def test_passwords_do_not_match(self):
        response = self.client.post(
            reverse("password_reset_confirm", kwargs={"uidb64": self.uidb64, "token": self.token}),
            data={
                "password": "StrongPassword999!",
                "password2": "StrongPassword888!",
            }
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Passwords do not match")

    def test_strong_password_reset_succeeds(self):
        new_pass = "VeryStrongP@ss123!#"
        response = self.client.post(
            reverse("password_reset_confirm", kwargs={"uidb64": self.uidb64, "token": self.token}),
            data={
                "password": new_pass,
                "password2": new_pass,
            }
        )
        self.assertRedirects(response, reverse("password_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_pass))
