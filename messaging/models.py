from django.conf import settings
from django.db import models


class Message(models.Model):
    """
    In-app messaging between users.
    Used for client-creator communication before/after appointments.
    """
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_messages",
        help_text="User who sent the message",
    )
    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="received_messages",
        help_text="User who receives the message",
    )
    content = models.TextField(help_text="Message content")
    is_read = models.BooleanField(
        default=False,
        help_text="Whether recipient has read the message",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
        verbose_name = "Message"
        verbose_name_plural = "Messages"
        indexes = [
            models.Index(fields=["sender", "recipient", "created_at"], name="msg_convo_idx"),
            models.Index(fields=["recipient", "is_read"], name="msg_unread_idx"),
            models.Index(fields=["created_at"], name="msg_created_idx"),
        ]

    def __str__(self):
        return f"{self.sender} -> {self.recipient}: {self.content[:30]}..."
