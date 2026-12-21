"""
Negative authorization tests for the Ujuzi.Space REST API.

These tests verify that the API correctly enforces domain policy and that
critical authorization bypasses introduced by calling ORM methods directly
(rather than through domain services) are prevented.

Scenarios covered
-----------------
1. Messaging: unauthorized sender/recipient pairs must receive HTTP 403.
2. Jobs: non-CLIENT roles must not be able to create jobs (HTTP 403).
3. Messaging: unauthenticated requests must be rejected with HTTP 401.
"""
import json
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from api.auth import create_access_token

User = get_user_model()

# ── Helpers ────────────────────────────────────────────────────────────────


def _auth_header(user):
    """Return the Authorization header dict for *user*."""
    token = create_access_token(user)
    return {"HTTP_AUTHORIZATION": f"Bearer {token}"}


# ── Fixtures ──────────────────────────────────────────────────────────────


def _make_client(username="api_client", email="apiclient@example.com"):
    return User.objects.create_user(
        username=username,
        email=email,
        password="StrongPass123!",
        role=User.Role.CLIENT,
        is_email_verified=True,
    )


def _make_creator(username="api_creator", email="apicreator@example.com"):
    return User.objects.create_user(
        username=username,
        email=email,
        password="StrongPass123!",
        role=User.Role.CREATOR,
        is_email_verified=True,
    )


# ── Messaging authorization tests ─────────────────────────────────────────


@override_settings(
    CLAMAV_FAIL_CLOSED=False,
    CLAMAV_HOST="",
)
class MessagingAuthorizationTests(TestCase):
    """
    Verify that POST /api/v1/messages/send/ enforces domain policy.

    The fix (routing through create_chat_message) means that any sender/
    recipient pair that does NOT satisfy can_message_user() must get HTTP 403,
    not a silently-created message record.
    """

    def setUp(self):
        # Two strangers: no shared appointment, workroom, or job.
        self.stranger_a = _make_client("stranger_a", "a@example.com")
        self.stranger_b = _make_client("stranger_b", "b@example.com")

        # A verified creator that any client CAN initiate with
        self.creator = _make_creator()
        from profiles.models import CreatorProfile
        CreatorProfile.objects.create(
            user=self.creator,
            city=CreatorProfile.County.NAIROBI,
            skill_category=CreatorProfile.Skill.GRAPHIC_DESIGN,
            is_verified=True,
        )

    # ── Unauthorized pairs ─────────────────────────────────────────────────

    def test_client_cannot_message_unrelated_client(self):
        """Client → unrelated client (no shared context) must be 403."""
        res = self.client.post(
            "/api/v1/messages/send/",
            data=json.dumps({"recipient_id": self.stranger_b.id, "content": "hello"}),
            content_type="application/json",
            **_auth_header(self.stranger_a),
        )
        self.assertEqual(res.status_code, 403, res.content)

    def test_user_cannot_message_self(self):
        """Self-messaging must be rejected by can_message_user logic → 403."""
        res = self.client.post(
            "/api/v1/messages/send/",
            data=json.dumps({"recipient_id": self.stranger_a.id, "content": "hello"}),
            content_type="application/json",
            **_auth_header(self.stranger_a),
        )
        self.assertEqual(res.status_code, 403, res.content)

    # ── Authorized pairs ───────────────────────────────────────────────────

    @patch("messaging.services.broadcast_chat_message", return_value=None)
    @patch("messaging.services.create_message_notification", return_value=None)
    def test_client_can_message_verified_creator(self, mock_notif, mock_broadcast):
        """Client → verified public creator must succeed (201/200)."""
        res = self.client.post(
            "/api/v1/messages/send/",
            data=json.dumps({"recipient_id": self.creator.id, "content": "Need help"}),
            content_type="application/json",
            **_auth_header(self.stranger_a),
        )
        self.assertIn(res.status_code, [200, 201], res.content)

    # ── Unauthenticated ───────────────────────────────────────────────────

    def test_unauthenticated_cannot_send_message(self):
        """No token → must be 401."""
        res = self.client.post(
            "/api/v1/messages/send/",
            data=json.dumps({"recipient_id": self.stranger_b.id, "content": "hello"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 401, res.content)

    def test_message_not_created_on_403(self):
        """Confirm the Message record is NOT persisted when policy rejects the send."""
        from messaging.models import Message

        initial_count = Message.objects.count()
        self.client.post(
            "/api/v1/messages/send/",
            data=json.dumps({"recipient_id": self.stranger_b.id, "content": "bypass?"}),
            content_type="application/json",
            **_auth_header(self.stranger_a),
        )
        self.assertEqual(Message.objects.count(), initial_count,
                         "A Message was created despite the policy rejection — auth bypass present!")


# ── Jobs authorization tests ───────────────────────────────────────────────


class JobsAuthorizationTests(TestCase):
    """
    Verify that POST /api/v1/jobs/ enforces the CLIENT-only guard.
    """

    def setUp(self):
        self.creator = _make_creator("jobs_creator", "jobcreator@example.com")
        self.client_user = _make_client("jobs_client", "jobclient@example.com")

    def test_creator_cannot_create_job(self):
        """Creator posting a job must receive 403."""
        payload = {
            "title": "Creator Abuse",
            "description": "Testing",
            "job_type": "ADVISORY",
            "skill_category": "GRAPHIC_DESIGN",
            "county": "NAIROBI",
            "budget_type": "NEGOTIABLE",
            "urgency": False,  # bool, not string
        }
        res = self.client.post(
            "/api/v1/jobs/",
            data=json.dumps(payload),
            content_type="application/json",
            **_auth_header(self.creator),
        )
        self.assertEqual(res.status_code, 403, res.content)

    def test_client_can_create_job(self):
        """CLIENT role posting a job must succeed."""
        payload = {
            "title": "Valid Client Job",
            "description": "Need legal help",
            "job_type": "ADVISORY",
            "skill_category": "GRAPHIC_DESIGN",
            "county": "NAIROBI",
            "budget_type": "NEGOTIABLE",
            "urgency": False,  # bool, not string
        }
        res = self.client.post(
            "/api/v1/jobs/",
            data=json.dumps(payload),
            content_type="application/json",
            **_auth_header(self.client_user),
        )
        self.assertIn(res.status_code, [200, 201], res.content)

    def test_unauthenticated_cannot_create_job(self):
        """No token → must be 401."""
        res = self.client.post(
            "/api/v1/jobs/",
            data=json.dumps({"title": "No auth"}),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 401, res.content)
