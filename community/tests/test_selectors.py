"""
Tests for community selectors — query functions that aggregate data for views.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase

from community.models import Notification
from community.selectors import (
    hub_update_payload,
    notifications_for_user,
    top_contributors,
    trending_skill_categories,
    unread_notification_count,
    unread_notifications_for_user,
)

User = get_user_model()


class TestNotificationSelectors(TestCase):
    """Tests for notification-related selector functions."""

    def setUp(self):
        self.user = User.objects.create_user(
            username="notif_test_user",
            email="notif@example.com",
            password="testpass123",
            role=User.Role.CLIENT,
        )

    def test_notifications_for_user_empty(self):
        """Returns empty queryset when user has no notifications."""
        result = notifications_for_user(self.user)
        self.assertEqual(result.count(), 0)

    def test_notifications_for_user_returns_ordered(self):
        """Notifications are ordered by created_at descending."""
        Notification.objects.create(recipient=self.user, title="First", message="msg1")
        Notification.objects.create(recipient=self.user, title="Second", message="msg2")
        result = list(notifications_for_user(self.user))
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].title, "Second")  # newest first

    def test_unread_notifications_for_user(self):
        """Only returns unread notifications."""
        Notification.objects.create(recipient=self.user, title="Unread", message="msg1", is_read=False)
        Notification.objects.create(recipient=self.user, title="Read", message="msg2", is_read=True)
        result = unread_notifications_for_user(self.user)
        self.assertEqual(result.count(), 1)
        self.assertEqual(result.first().title, "Unread")

    def test_unread_notification_count(self):
        """Returns correct count of unread notifications."""
        Notification.objects.create(recipient=self.user, title="N1", message="m1", is_read=False)
        Notification.objects.create(recipient=self.user, title="N2", message="m2", is_read=False)
        Notification.objects.create(recipient=self.user, title="N3", message="m3", is_read=True)
        self.assertEqual(unread_notification_count(self.user), 2)


class TestTopContributors(TestCase):
    """Tests for top_contributors selector."""

    def setUp(self):
        self.user1 = User.objects.create_user(
            username="contrib1", email="c1@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )
        self.user2 = User.objects.create_user(
            username="contrib2", email="c2@example.com",
            password="testpass123", role=User.Role.CREATOR,
        )

    def test_top_contributors_returns_list(self):
        """Returns a list of users (may be empty)."""
        result = top_contributors(limit=5)
        self.assertIsInstance(result, list)

    def test_top_contributors_respects_limit(self):
        """Does not exceed the requested limit."""
        result = top_contributors(limit=2)
        self.assertLessEqual(len(result), 2)


class TestTrendingSkillCategorys(TestCase):
    """Tests for trending_skill_categories selector."""

    def test_trending_skill_categories_returns_list(self):
        result = trending_skill_categories(limit=5)
        self.assertIsInstance(result, list)

    def test_trending_skill_categories_respects_limit(self):
        result = trending_skill_categories(limit=3)
        self.assertLessEqual(len(result), 3)


class TestHubUpdatePayload(TestCase):
    """Tests for hub_update_payload function."""

    def test_hub_update_payload_returns_list(self):
        result = hub_update_payload(limit=3)
        self.assertIsInstance(result, list)

    def test_hub_update_payload_respects_limit(self):
        result = hub_update_payload(limit=2)
        self.assertLessEqual(len(result), 2)
