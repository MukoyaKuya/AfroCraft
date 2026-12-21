from django.conf import settings
from django.db import models

from users.models import User


class WorkRoom(models.Model):
    """
    Private collaborative workspace shared between a client and their creator.
    Links to a Job or Appointment for context.
    """

    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        CLOSED = "CLOSED", "Closed"

    client = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="client_workrooms",
        limit_choices_to={"role": User.Role.CLIENT},
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="creator_workrooms",
    )
    title = models.CharField(max_length=200)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    job = models.ForeignKey(
        "jobs.Job",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workrooms",
    )
    appointment = models.ForeignKey(
        "bookings.Appointment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="workrooms",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        verbose_name = "WorkRoom"
        verbose_name_plural = "WorkRooms"
        indexes = [
            models.Index(fields=["client", "status"], name="workroom_client_idx"),
            models.Index(fields=["creator", "status"], name="workroom_creator_idx"),
        ]

    def __str__(self):
        return f"WorkRoom: {self.title} ({self.client.username} / {self.creator.username})"



class WorkNote(models.Model):
    """
    A threaded note/comment inside a WorkRoom.
    Both client and creator can post notes.
    """

    room = models.ForeignKey(
        "workrooms.WorkRoom",
        on_delete=models.CASCADE,
        related_name="notes",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="work_notes",
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Note by {self.author.username} in {self.room.title}"
