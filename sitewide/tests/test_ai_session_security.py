import json

from django.test import TestCase, override_settings
from django.urls import reverse

from ai_assistant.models import AIChatMessage, AIChatSession
from users.models import User


@override_settings(LOAD_TEST_AI_MOCK=True)
class AIChatSessionSecurityTests(TestCase):
    def test_authenticated_user_cannot_reuse_another_users_session_id(self):
        owner = User.objects.create_user(
            username="session-owner",
            email="owner@example.com",
            password="StrongPass123!",
        )
        requester = User.objects.create_user(
            username="requester",
            email="requester@example.com",
            password="StrongPass123!",
        )
        other_session = AIChatSession.objects.create(user=owner)

        self.client.force_login(requester)
        response = self.client.post(
            reverse("ai_chat_api"),
            data=json.dumps({
                "message": "I need help with a land title dispute in Kenya.",
                "session_id": str(other_session.session_id),
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertNotEqual(payload["session_id"], str(other_session.session_id))
        self.assertFalse(AIChatMessage.objects.filter(session=other_session).exists())
        self.assertTrue(AIChatSession.objects.filter(session_id=payload["session_id"], user=requester).exists())
