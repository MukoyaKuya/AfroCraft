from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from identity.forms import ClientRegistrationForm, CreatorRegistrationForm
from users.models import User

VALID_PASSWORD = "StrongPass123!"


class RegistrationFormTests(TestCase):
    def test_client_registration_page_renders(self):
        response = self.client.get(reverse("client_register"))

        self.assertEqual(response.status_code, 200)

    def test_creator_registration_page_renders(self):
        response = self.client.get(reverse("creator_register"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-target="creator-password"')
        self.assertContains(response, 'data-target="creator-password-confirm"')
        self.assertContains(response, 'aria-label="Show password"', count=2)

    def test_client_registration_form_hashes_password(self):
        form = ClientRegistrationForm(
            data={
                "first_name": "Amina",
                "last_name": "Client",
                "username": "amina_client",
                "email": "amina@example.com",
                "password": VALID_PASSWORD,
                "password2": VALID_PASSWORD,
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()

        self.assertNotEqual(user.password, VALID_PASSWORD)
        self.assertTrue(user.check_password(VALID_PASSWORD))

    def test_creator_registration_form_uses_password2_confirmation(self):
        form = CreatorRegistrationForm(
            data={
                "first_name": "Brian",
                "last_name": "Creator",
                "username": "brian_creator",
                "email": "brian@example.com",
                "password": VALID_PASSWORD,
                "password2": "DifferentPass123!",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("password2", form.errors)

    def test_duplicate_email_is_rejected(self):
        User.objects.create_user(username="existing", email="taken@example.com", password=VALID_PASSWORD)
        form = ClientRegistrationForm(
            data={
                "first_name": "New",
                "last_name": "Client",
                "username": "new_client",
                "email": "taken@example.com",
                "password": VALID_PASSWORD,
                "password2": VALID_PASSWORD,
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)

    @patch("community.tasks.send_email_async.delay")
    def test_client_registration_queues_email_work(self, mock_delay):
        response = self.client.post(
            reverse("client_register"),
            data={
                "first_name": "Quick",
                "last_name": "Client",
                "username": "quick_client",
                "email": "quick@example.com",
                "password": VALID_PASSWORD,
                "password2": VALID_PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 302)
        # Verification and welcome emails are both queued via Celery rather than
        # sent inline, so registration doesn't block on SMTP.
        self.assertEqual(mock_delay.call_count, 2)
        recipients = [call.kwargs["recipient_list"] for call in mock_delay.call_args_list]
        self.assertEqual(recipients, [["quick@example.com"], ["quick@example.com"]])
