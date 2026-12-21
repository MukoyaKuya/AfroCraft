import uuid

from django.conf import settings
from django.db import models

from profiles.models import CreatorProfile


class AIChatSession(models.Model):
    """
    Stores a conversation session with the Ujuzi.Space AI project assistant.
    """
    class Status(models.TextChoices):
        WAITING = "WAITING", "Waiting"
        PROCESSING = "PROCESSING", "Processing"
        COMPLETE = "COMPLETE", "Complete"
        ERROR = "ERROR", "Error"

    user = models.ForeignKey(settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        help_text="User involved in the chat (optional for guests)"
    )
    session_id = models.UUIDField(
        default=uuid.uuid4,
        unique=True,
        editable=False,
        help_text="Unique session identifier"
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.WAITING,
        help_text="Processing status of the AI response"
    )
    summary = models.TextField(
        blank=True,
        help_text="AI-generated summary of the user's project or request"
    )
    suggested_category = models.CharField(
        max_length=50,
        blank=True,
        choices=CreatorProfile.Skill.choices,
        help_text="AI-detected skill category"
    )
    error_message = models.TextField(
        blank=True,
        default="",
        help_text="Error message if the AI response failed"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"AI Session {str(self.session_id)[:8]} ({self.get_status_display()})"


class AIChatMessage(models.Model):
    """
    Individual messages within an AI chat session.
    """
    class Role(models.TextChoices):
        USER = 'USER', 'User'
        AI = 'AI', 'AI Assistant'

    session = models.ForeignKey(
        AIChatSession,
        on_delete=models.CASCADE,
        related_name='messages'
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."
