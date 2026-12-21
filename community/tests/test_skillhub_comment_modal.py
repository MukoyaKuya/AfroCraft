from django.test import TestCase
from django.urls import reverse

from community.models import Answer, Question
from users.models import User


class SkillHubCommentModalTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="comment_modal_user",
            email="comment-modal@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )
        self.question = Question.objects.create(
            author=self.user,
            title="A question for discussion",
            content="What does the community think?",
        )
        Answer.objects.create(
            question=self.question,
            author=self.user,
            content="A representative discussion response.",
        )
        self.other_user = User.objects.create_user(
            username="comment_reply_user",
            email="comment-reply@example.com",
            password="StrongPass123!",
            role=User.Role.CLIENT,
            is_email_verified=True,
        )

    def test_comment_partial_uses_light_discussion_ui(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("question_detail", args=[self.question.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Discussion")
        self.assertContains(response, "Share your perspective...")
        self.assertContains(response, 'aria-label="Post comment"')
        self.assertContains(response, "bg-orange-50/40")
        self.assertContains(response, "grid-cols-[48px_minmax(0,1fr)]")
        self.assertContains(response, "text-left")
        self.assertContains(response, "discussion-comment-content")
        self.assertContains(response, "discussion-comment-text")
        self.assertContains(response, "discussion-comment-row")
        self.assertContains(response, "discussion-comment-main")
        self.assertContains(response, "text-align: left !important")
        self.assertContains(response, "width: 100%")
        self.assertContains(response, "white-space: pre-wrap")
        self.assertContains(response, "border-b border-gray-100")
        self.assertContains(response, "flex-shrink-0")
        self.assertNotContains(response, "dark:bg-gray-900")

    def test_ajax_reply_is_saved_and_rendered_below_parent_comment(self):
        parent = self.question.answers.get(parent__isnull=True)
        self.client.force_login(self.other_user)

        response = self.client.post(
            reverse("question_detail", args=[self.question.pk]),
            {"content": "This belongs under the parent.", "parent_id": parent.pk},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        reply = Answer.objects.get(content="This belongs under the parent.")
        self.assertEqual(reply.parent, parent)
        self.assertEqual(response.json()["parent_id"], parent.pk)

        modal = self.client.get(
            reverse("question_detail", args=[self.question.pk]),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertContains(modal, "discussion-replies")
        self.assertContains(modal, "discussion-reply-row")
        self.assertContains(modal, "discussion-reply-content")
        self.assertContains(modal, "This belongs under the parent.")
        self.assertContains(modal, "1 reply")

    def test_feed_has_compact_light_comment_modal_shell(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("skill_hub"))

        self.assertContains(response, 'id="comment-modal-content"')
        self.assertContains(response, "h-[min(86vh,820px)]")
        self.assertContains(response, "max-w-4xl")
        self.assertContains(response, "rounded-3xl")
        self.assertNotContains(response, "dark:bg-gray-900 w-full max-w-2xl")
