from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification
from profiles.models import CreatorProfile, SavedCreator
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RealtimeCreatorProfileNotificationTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="liked_creator",
            email="creator@example.com",
            password=self.password,
            first_name="Liked",
            last_name="Creator",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.client_user = User.objects.create_user(
            username="profile_liker",
            email="client@example.com",
            password=self.password,
            first_name="Profile",
            last_name="Liker",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator = CreatorProfile.objects.create(user=self.creator_user)

    def test_profile_like_notifies_creator_in_realtime(self):
        layer = FakeChannelLayer()
        self.client.force_login(self.client_user)

        with patch("community.notifications.get_channel_layer", return_value=layer):
            response = self.client.post(reverse("creator_toggle_save", args=[self.creator.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["saved"])
        notification = Notification.objects.get(recipient=self.creator_user)
        self.assertEqual(notification.title, "Profile Liked")
        self.assertIn("liked your creator profile", notification.message)
        self.assertEqual(layer.sent[0][0], f"notifications_{self.creator_user.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)

    def test_profile_unlike_does_not_create_notification(self):
        SavedCreator.objects.create(client=self.client_user, creator=self.creator)
        self.client.force_login(self.client_user)

        response = self.client.post(reverse("creator_toggle_save", args=[self.creator.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.json()["saved"])
        self.assertFalse(Notification.objects.exists())

    def test_self_profile_like_does_not_create_notification(self):
        self.client.force_login(self.creator_user)

        response = self.client.post(reverse("creator_toggle_save", args=[self.creator.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["saved"])
        self.assertFalse(Notification.objects.exists())
