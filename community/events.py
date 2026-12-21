"""Community-owned domain event handlers."""

from django.contrib.auth import get_user_model

from common.domain_events import register
from community.notifications import create_notification

User = get_user_model()


@register("notification.requested")
def handle_notification_requested(event):
    payload = event.payload
    recipient = User.objects.get(pk=payload["recipient_id"])
    create_notification(
        recipient=recipient,
        title=payload["title"],
        message=payload["message"],
        link=payload.get("link"),
    )
