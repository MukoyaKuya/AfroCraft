from django.test import TestCase
from django.urls import reverse

from messaging.models import Message
from users.models import User


class MessagingDomainViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="domain_message_user",
            email="domain-message-user@example.com",
            password="StrongPass123!",
            is_email_verified=True,
        )
        self.partner = User.objects.create_user(
            username="domain_message_partner",
            email="domain-message-partner@example.com",
            password="StrongPass123!",
            is_email_verified=True,
        )

    def test_inbox_lists_existing_conversation(self):
        Message.objects.create(sender=self.partner, recipient=self.user, content="Hello")
        self.client.force_login(self.user)

        response = self.client.get(reverse("inbox"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.partner.username)

    def test_conversation_marks_received_messages_read(self):
        message = Message.objects.create(
            sender=self.partner,
            recipient=self.user,
            content="Please review this.",
            is_read=False,
        )
        self.client.force_login(self.user)

        response = self.client.get(reverse("conversation", args=[self.partner.pk]))

        message.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertTrue(message.is_read)
        self.assertContains(response, "Please review this.")

    def test_non_post_send_redirects_to_inbox(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("send_message", args=[self.partner.pk]))

        self.assertRedirects(response, reverse("inbox"))
