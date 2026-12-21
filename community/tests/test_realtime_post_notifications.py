from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from community.models import Notification, Question
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RealtimePostNotificationTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        self.author = User.objects.create_user(
            username="post_author",
            email="author@example.com",
            password=self.password,
            first_name="Post",
            last_name="Author",
        )
        self.actor = User.objects.create_user(
            username="post_actor",
            email="actor@example.com",
            password=self.password,
            first_name="Post",
            last_name="Actor",
        )
        self.question = Question.objects.create(
            author=self.author,
            title="Land title transfer",
            content="How do I transfer a title?",
        )

    def test_like_notifies_post_author_in_realtime(self):
        layer = FakeChannelLayer()
        self.client.login(username=self.actor.username, password=self.password)

        with patch("community.notifications.get_channel_layer", return_value=layer):
            response = self.client.post(reverse("toggle_question_upvote", args=[self.question.pk]))

        self.assertEqual(response.status_code, 200)
        notification = Notification.objects.get(recipient=self.author)
        self.assertEqual(notification.title, "New Like")
        self.assertIn("liked your post", notification.message)
        self.assertEqual(layer.sent[0][0], f"notifications_{self.author.pk}")
        self.assertEqual(layer.sent[0][1]["id"], notification.id)

    def test_unlike_does_not_create_notification(self):
        self.question.votes.add(self.actor)
        self.client.login(username=self.actor.username, password=self.password)

        response = self.client.post(reverse("toggle_question_upvote", args=[self.question.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.exists())

    def test_self_like_does_not_create_notification(self):
        self.client.login(username=self.author.username, password=self.password)

        response = self.client.post(reverse("toggle_question_upvote", args=[self.question.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.exists())

    def test_comment_notifies_post_author_in_realtime(self):
        layer = FakeChannelLayer()
        self.client.login(username=self.actor.username, password=self.password)

        with patch("community.notifications.get_channel_layer", return_value=layer):
            response = self.client.post(
                reverse("question_detail", args=[self.question.pk]),
                {"content": "This is helpful context."},
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )

        self.assertEqual(response.status_code, 200)
        notification = Notification.objects.get(recipient=self.author, title="New Comment")
        self.assertEqual(notification.title, "New Comment")
        self.assertIn("New answer on your question", notification.message)
        comment_push = [message for _, message in layer.sent if message["id"] == notification.id][0]
        self.assertEqual(comment_push["title"], "New Comment")

    def test_vuma_notifies_original_post_author_in_realtime(self):
        layer = FakeChannelLayer()
        self.client.login(username=self.actor.username, password=self.password)

        with patch("community.notifications.get_channel_layer", return_value=layer):
            response = self.client.post(reverse("repost_question", args=[self.question.pk]))

        self.assertEqual(response.status_code, 200)
        notification = Notification.objects.get(recipient=self.author)
        self.assertEqual(notification.title, "Post Vumisha'd")
        self.assertIn("vumisha'd your post", notification.message)
        self.assertEqual(notification.link, f"/questions/{self.question.pk}/")
        self.assertEqual(layer.sent[0][0], f"notifications_{self.author.pk}")

    def test_self_vuma_does_not_create_notification(self):
        self.client.login(username=self.author.username, password=self.password)

        response = self.client.post(reverse("repost_question", args=[self.question.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Notification.objects.exists())
