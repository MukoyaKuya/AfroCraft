from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification
from messaging.models import Message
from messaging.permissions import can_message_user
from profiles.models import CreatorProfile
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RealtimeMessageTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        self.sender = User.objects.create_user(
            username="message_sender",
            email="sender@example.com",
            password=self.password,
            is_email_verified=True,
        )
        self.recipient = User.objects.create_user(
            username="message_recipient",
            email="recipient@example.com",
            password=self.password,
            is_email_verified=True,
        )

    def test_http_send_rejects_unrelated_users(self):
        self.client.force_login(self.sender)

        response = self.client.post(
            reverse("send_message", args=[self.recipient.pk]),
            {"content": "Hello, can we discuss my lease?"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Message.objects.exists())

    def test_client_can_start_conversation_with_verified_professional(self):
        self.recipient.role = User.Role.CREATOR
        self.recipient.save(update_fields=["role"])
        CreatorProfile.objects.create(user=self.recipient, is_verified=True)

        self.assertTrue(can_message_user(self.sender, self.recipient))

    def test_existing_conversation_allows_reply(self):
        Message.objects.create(sender=self.recipient, recipient=self.sender, content="Can you share more context?")

        self.assertTrue(can_message_user(self.sender, self.recipient))

    def test_http_send_broadcasts_chat_message_and_alert(self):
        layer = FakeChannelLayer()
        self.recipient.role = User.Role.CREATOR
        self.recipient.save(update_fields=["role"])
        CreatorProfile.objects.create(user=self.recipient, is_verified=True)
        self.client.force_login(self.sender)

        with (
            patch("messaging.services.get_channel_layer", return_value=layer),
            patch("community.notifications.get_channel_layer", return_value=layer),
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(
                reverse("send_message", args=[self.recipient.pk]),
                {"content": "Hello, can we discuss my lease?"},
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )

        self.assertEqual(response.status_code, 200)
        msg = Message.objects.get(sender=self.sender, recipient=self.recipient)
        notification = Notification.objects.get(recipient=self.recipient, title="New Message")

        chat_events = [event for event in layer.sent if event[0] == f"chat_{self.sender.pk}_{self.recipient.pk}"]
        notification_events = [event for event in layer.sent if event[0] == f"notifications_{self.recipient.pk}"]

        self.assertEqual(chat_events[0][1]["type"], "chat.message")
        self.assertEqual(chat_events[0][1]["message_id"], msg.id)
        self.assertEqual(chat_events[0][1]["content"], msg.content)
        self.assertEqual(notification_events[0][1]["type"], "notification.message")
        self.assertEqual(notification_events[0][1]["id"], notification.id)

    def test_empty_http_send_does_not_create_or_broadcast(self):
        layer = FakeChannelLayer()
        self.client.force_login(self.sender)

        with patch("messaging.services.get_channel_layer", return_value=layer):
            response = self.client.post(
                reverse("send_message", args=[self.recipient.pk]),
                {"content": "   "},
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(Message.objects.exists())
        self.assertEqual(layer.sent, [])

    def test_conversation_uses_compact_chat_workspace(self):
        Message.objects.create(sender=self.recipient, recipient=self.sender, content="Can you share more context?")
        self.client.force_login(self.sender)

        response = self.client.get(reverse("conversation", args=[self.recipient.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "h-[calc(100dvh-64px)]")
        self.assertContains(response, 'id="messages-container"')
        self.assertContains(response, 'id="send-btn"')
        self.assertContains(response, ">Send</span>")
        self.assertContains(response, "left-4 md:left-8 items-start")
        self.assertNotContains(response, "Quick Links")

    def test_floating_messaging_launcher_is_avatar_circle(self):
        self.client.force_login(self.sender)

        response = self.client.get(reverse("jobs_list"))

        self.assertContains(response, 'id="floating-chat-btn"')
        self.assertContains(response, 'aria-label="Open messaging"')
        self.assertContains(response, "h-16 w-16 rounded-full")
        self.assertContains(response, 'id="floating-badge"')
        self.assertNotContains(response, 'group-hover:text-[#0A66C2]')
