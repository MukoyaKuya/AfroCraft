import io
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from community.models import Answer, Question, SavedQuestion
from community.skillhub_feed import (
    push_hub_post_comment_updated,
    push_hub_post_like_updated,
)
from content.models import Article
from users.models import User


def _valid_png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (2, 2), color=(241, 90, 36)).save(buf, format="PNG")
    return buf.getvalue()


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    },
)
class SkillHubLiveFeedTests(TestCase):
    password = "StrongPass123!"

    def setUp(self):
        # hub_update_payload caches for 120s; clear so tests don't leak into each other.
        cache.clear()
        self.author = User.objects.create_user(
            username="feed_author",
            email="feed-author@example.com",
            password=self.password,
            is_email_verified=True,
        )
        self.viewer = User.objects.create_user(
            username="feed_viewer",
            email="feed-viewer@example.com",
            password=self.password,
            is_email_verified=True,
        )

    def test_ask_question_broadcasts_post_created_event(self):
        layer = FakeChannelLayer()
        self.client.force_login(self.author)

        with (
            patch("community.skillhub_feed.get_channel_layer", return_value=layer),
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(reverse("ask_question"), {
                    "title": "Can a landlord lock a tenant out?",
                    "content": "Need quick advice on a tenancy issue.",
                    "skill_category": "UI_UX",
                })

        self.assertEqual(response.status_code, 302, response.content[:500])
        question = Question.objects.get(title="Can a landlord lock a tenant out?")
        self.assertEqual(layer.sent[0][0], "skillhub_feed")
        self.assertEqual(layer.sent[0][1]["type"], "hub.post.created")
        self.assertEqual(layer.sent[0][1]["id"], question.id)
        self.assertEqual(layer.sent[0][1]["skill_category"], "UI_UX")

    def test_inline_composer_creates_post_without_page_redirect(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse("ask_question"),
            {
                "title": "Can parties agree to mediate this dispute?",
                "content": "I would like the community to discuss when mediation is most effective.",
                "skill_category": "OTHER",
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 201)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["skill_category"], "OTHER")
        self.assertTrue(Question.objects.filter(pk=data["id"]).exists())

    def test_inline_composer_creates_post_with_image(self):
        self.client.force_login(self.author)
        image = SimpleUploadedFile(
            "discussion.png",
            _valid_png_bytes(),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("ask_question"),
            {
                "title": "Can the community discuss this image?",
                "content": "This post checks that image uploads work inside the SkillHub composer.",
                "skill_category": "",
                "image": image,
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 201, response.content)
        question = Question.objects.get(pk=response.json()["id"])
        self.assertTrue(question.image.name.startswith("questions/images/"))
        self.assertLess(len(question.image.name), 100)

    def test_inline_composer_shortens_long_image_filename(self):
        self.client.force_login(self.author)
        image = SimpleUploadedFile(
            f'{"very-long-camera-filename-" * 8}.png',
            _valid_png_bytes(),
            content_type="image/png",
        )

        response = self.client.post(
            reverse("ask_question"),
            {
                "title": "Does a long image filename still post?",
                "content": "This verifies that long camera filenames cannot break SkillHub image posts.",
                "image": image,
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 201, response.content)
        question = Question.objects.get(pk=response.json()["id"])
        self.assertLess(len(question.image.name), 100)

    def test_skillhub_contains_inline_post_composer(self):
        self.client.force_login(self.author)

        response = self.client.get(reverse("skill_hub"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="hub-composer-form"')
        self.assertContains(response, 'class="start-input composer-trigger open-composer"')
        self.assertContains(response, 'name="skill_category"')

    def test_vuma_broadcasts_spread_post_created_event(self):
        original = Question.objects.create(
            author=self.author,
            title="Public procurement dispute",
            content="What is the review process?",
            skill_category="OTHER",
        )
        layer = FakeChannelLayer()
        self.client.force_login(self.viewer)

        with (
            patch("community.skillhub_feed.get_channel_layer", return_value=layer),
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(reverse("repost_question", args=[original.pk]))

        spread = Question.objects.get(repost_of=original)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(layer.sent[0][0], "skillhub_feed")
        self.assertEqual(layer.sent[0][1]["id"], spread.id)
        self.assertTrue(layer.sent[0][1]["is_repost"])

    def test_live_post_endpoint_renders_for_requesting_user(self):
        question = Question.objects.create(
            author=self.author,
            title="Employment contract question",
            content="Can I enforce a notice clause?",
            skill_category="VIRTUAL_ASSISTANCE",
        )
        question.votes.add(self.viewer)
        SavedQuestion.objects.create(user=self.viewer, question=question)
        self.client.force_login(self.viewer)

        response = self.client.get(reverse("skill_hub_post_partial", args=[question.pk]))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["id"], question.id)
        self.assertEqual(data["skill_category"], "VIRTUAL_ASSISTANCE")
        self.assertIn(f'data-id="{question.id}"', data["html"])
        self.assertIn("Employment contract question", data["html"])
        self.assertIn("liked", data["html"])
        self.assertIn("Saved", data["html"])

    def test_live_post_uses_role_specific_verified_badge_color(self):
        self.author.is_identity_verified = True
        self.author.save(update_fields=["is_identity_verified"])
        question = Question.objects.create(
            author=self.author,
            title="Client verification color",
            content="Verified client badges should be blue.",
        )
        self.client.force_login(self.viewer)

        response = self.client.get(reverse("skill_hub_post_partial", args=[question.pk]))

        self.assertIn("verified-badge-blue", response.json()["html"])

        self.author.role = User.Role.CREATOR
        self.author.save(update_fields=["role"])
        response = self.client.get(reverse("skill_hub_post_partial", args=[question.pk]))

        self.assertIn("verified-badge-orange", response.json()["html"])

    def test_like_update_broadcasts_authoritative_count(self):
        layer = FakeChannelLayer()

        with patch("community.skillhub_feed.get_channel_layer", return_value=layer):
            push_hub_post_like_updated(42, self.viewer.pk, True, 7)

        self.assertEqual(layer.sent[0][0], "skillhub_feed")
        self.assertEqual(layer.sent[0][1], {
            "type": "hub.post.like.updated",
            "id": 42,
            "voter_id": self.viewer.pk,
            "voted": True,
            "like_count": 7,
        })

    def test_comment_update_broadcasts_authoritative_count(self):
        layer = FakeChannelLayer()

        with patch("community.skillhub_feed.get_channel_layer", return_value=layer):
            push_hub_post_comment_updated(42, 3)

        self.assertEqual(layer.sent[0][0], "skillhub_feed")
        self.assertEqual(layer.sent[0][1], {
            "type": "hub.post.comment.updated",
            "id": 42,
            "comment_count": 3,
        })

    def test_comment_endpoint_broadcasts_live_update(self):
        question = Question.objects.create(
            author=self.author,
            title="Live comments",
            content="Should update comment count without refreshing.",
        )
        self.client.force_login(self.viewer)

        with (
            patch("community.qa.push_hub_post_comment_updated") as push_update,
            self.captureOnCommitCallbacks(execute=True),
        ):
            response = self.client.post(
                reverse("question_detail", args=[question.pk]),
                {"content": "This is a new comment."},
                HTTP_X_REQUESTED_WITH="XMLHttpRequest",
            )

        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["success"])
        self.assertEqual(response.json()["comment_count"], 1)
        push_update.assert_called_once_with(question.pk, 1)

    def test_like_endpoint_broadcasts_live_update(self):
        question = Question.objects.create(
            author=self.author,
            title="Live likes",
            content="Should update without refreshing.",
        )
        layer = FakeChannelLayer()
        self.client.force_login(self.viewer)

        with patch("community.skillhub_feed.get_channel_layer", return_value=layer):
            response = self.client.post(reverse("toggle_question_upvote", args=[question.pk]))

        self.assertEqual(response.status_code, 200)
        like_event = [message for _, message in layer.sent if message["type"] == "hub.post.like.updated"][0]
        self.assertEqual(like_event["id"], question.pk)
        self.assertEqual(like_event["voter_id"], self.viewer.pk)
        self.assertTrue(like_event["voted"])
        self.assertEqual(like_event["like_count"], 1)

    def test_like_count_reconciliation_returns_authoritative_state(self):
        liked = Question.objects.create(
            author=self.author,
            title="Liked post",
            content="This post has one like.",
        )
        unliked = Question.objects.create(
            author=self.author,
            title="Unliked post",
            content="This post has no likes.",
        )
        liked.votes.add(self.viewer)
        Answer.objects.create(
            question=liked,
            author=self.author,
            content="First comment.",
        )
        self.client.force_login(self.viewer)

        response = self.client.get(
            reverse("skill_hub_like_counts"),
            {"ids": f"{liked.pk},{unliked.pk},invalid"},
        )

        self.assertEqual(response.status_code, 200)
        posts = {post["id"]: post for post in response.json()["posts"]}
        self.assertEqual(posts[liked.pk]["like_count"], 1)
        self.assertEqual(posts[liked.pk]["comment_count"], 1)
        self.assertTrue(posts[liked.pk]["liked"])
        self.assertEqual(posts[unliked.pk]["like_count"], 0)
        self.assertEqual(posts[unliked.pk]["comment_count"], 0)
        self.assertFalse(posts[unliked.pk]["liked"])

    def test_latest_updates_prioritizes_fresh_skillhub_activity(self):
        old_time = timezone.now() - timezone.timedelta(days=7)
        for index in range(3):
            article = Article.objects.create(
                title=f"Old legal article {index}",
                slug=f"old-legal-article-{index}",
                content="Older article content.",
                is_published=True,
            )
            Article.objects.filter(pk=article.pk).update(created_at=old_time)

        question = Question.objects.create(
            author=self.author,
            title="Fresh SkillHub discussion",
            content="This should appear before old articles.",
        )

        response = self.client.get(reverse("skill_hub_updates"))

        self.assertEqual(response.status_code, 200)
        updates = response.json()["updates"]
        self.assertEqual(updates[0]["title"], question.title)
        self.assertEqual(updates[0]["type"], "post")

    def test_latest_updates_uses_new_comment_activity(self):
        old_time = timezone.now() - timezone.timedelta(days=7)
        question = Question.objects.create(
            author=self.author,
            title="Older post with fresh comment",
            content="A new comment should move this back into latest updates.",
        )
        Question.objects.filter(pk=question.pk).update(created_at=old_time)

        Answer.objects.create(
            question=question,
            author=self.viewer,
            content="Fresh comment.",
        )

        response = self.client.get(reverse("skill_hub_updates"))

        self.assertEqual(response.status_code, 200)
        updates = response.json()["updates"]
        self.assertEqual(updates[0]["title"], question.title)
        self.assertEqual(updates[0]["type"], "comment")
        self.assertIn("New comment", updates[0]["meta"])
