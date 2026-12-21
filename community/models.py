from django.conf import settings
from django.db import models
from django.urls import reverse

from community.validators import validate_image_file
from profiles.models import CreatorProfile


class Notification(models.Model):
    """
    In-app notifications for users.
    """
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        help_text="User receiving the notification",
    )
    title = models.CharField(max_length=255, default="Notification")
    message = models.TextField()
    link = models.CharField(
        max_length=255,
        null=True,
        blank=True,
        help_text="Link to relevant resource",
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Notification"
        verbose_name_plural = "Notifications"
        indexes = [
            models.Index(fields=["recipient", "is_read"], name="notif_unread_idx"),
            models.Index(fields=["-created_at"], name="notif_created_idx"),
        ]

    def __str__(self):
        return f"{self.title} - {self.recipient.email}"


class Question(models.Model):
    """
    Public Q&A questions asked by any user (Client or Creator).
    Part of the community engagement feature.
    """

    title = models.CharField(max_length=255, help_text="Brief question title")
    content = models.TextField(help_text="Detailed description of the question")
    image = models.ImageField(
        upload_to="questions/images/",
        blank=True,
        null=True,
        validators=[validate_image_file],
        help_text="Optional image attachment (JPEG/PNG only)",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="questions",
        help_text="User who asked the question",
    )
    repost_of = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reposts",
        help_text="The original post if this is a repost",
    )
    skill_category = models.CharField(
        max_length=20,
        choices=CreatorProfile.Skill.choices,
        blank=True,
        null=True,
        help_text="Related skill category",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    votes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="voted_questions",
        blank=True,
    )
    views = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = "Question"
        verbose_name_plural = "Questions"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at"], name="question_created_idx"),
            models.Index(fields=["skill_category", "-created_at"], name="question_practice_idx"),
            models.Index(fields=["author", "-created_at"], name="question_author_idx"),
            models.Index(fields=["-views"], name="question_views_idx"),
        ]

    def get_absolute_url(self):
        return reverse("question_detail", kwargs={"pk": self.pk})

    def __str__(self):
        return self.title

    @property
    def answer_count(self):
        return self.answers.count()


class SavedQuestion(models.Model):
    """Questions saved by users for later."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="saved_questions",
    )
    question = models.ForeignKey(
        "community.Question",
        on_delete=models.CASCADE,
        related_name="saved_by",
    )
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["user", "question"]
        ordering = ["-saved_at"]


class Answer(models.Model):
    """
    Answers to questions - any user can provide answers.
    Creators get special badge.
    """

    question = models.ForeignKey(
        "community.Question",
        on_delete=models.CASCADE,
        related_name="answers",
        help_text="The question being answered",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="answers",
        help_text="User who provided the answer",
    )
    content = models.TextField(help_text="The answer content")
    is_accepted = models.BooleanField(
        default=False,
        help_text="Whether this answer was accepted by question author",
    )
    votes = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        related_name="voted_answers",
        blank=True,
        help_text="Users who upvoted this answer",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
        help_text="Parent answer if this is a reply",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Answer"
        verbose_name_plural = "Answers"
        ordering = ["-is_accepted", "-created_at"]

    def __str__(self):
        return f"Answer by {self.author.get_full_name() or self.author.username} to '{self.question.title[:50]}...'"
