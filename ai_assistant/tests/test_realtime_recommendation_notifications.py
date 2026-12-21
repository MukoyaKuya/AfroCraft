from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification
from profiles.models import ClientRecommendation, CreatorProfile
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RealtimeRecommendationNotificationTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        self.creator_user = User.objects.create_user(
            username="recommended_creator",
            email="creator@example.com",
            password=self.password,
            first_name="Recommended",
            last_name="Creator",
            role=User.Role.CREATOR,
            is_email_verified=True,
        )
        self.client_user = User.objects.create_user(
            username="recommending_client",
            email="client@example.com",
            password=self.password,
            first_name="Recommending",
            last_name="Client",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.creator = CreatorProfile.objects.create(user=self.creator_user)

    def test_client_recommendation_notifies_creator_in_realtime(self):
        layer = FakeChannelLayer()

        with patch("community.notifications.get_channel_layer", return_value=layer):
            recommendation = ClientRecommendation.objects.create(
                creator=self.creator,
                client=self.client_user,
                rating=5,
                comment="Excellent help and clear communication.",
            )

        notification = Notification.objects.get(recipient=self.creator_user)
        self.assertEqual(notification.title, "New Recommendation")
        self.assertIn("recommended your creator profile", notification.message)
        self.assertEqual(notification.link, reverse("creator_detail", args=[self.creator.pk]))
        self.assertEqual(layer.sent[0][0], f"notifications_{self.creator_user.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)
        self.assertEqual(layer.sent[0][1]["title"], "New Recommendation")
        self.assertEqual(recommendation.creator, self.creator)
