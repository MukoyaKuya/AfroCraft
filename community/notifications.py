import logging

from channels.layers import get_channel_layer
from django.utils import timezone

from common.realtime import send_group_event
from community.models import Notification
from community.realtime import notification_group_name

logger = logging.getLogger(__name__)


def create_notification(recipient, title, message, link=None):
    """
    Create an in-app notification and push it to the recipient's live WebSocket.
    WebSocket delivery is best-effort; the database notification is the source of truth.
    """
    notification = Notification.objects.create(
        recipient=recipient,
        title=title,
        message=message,
        link=link,
    )
    return notification


def push_notification(notification):
    channel_layer = get_channel_layer()
    created_at = timezone.localtime(notification.created_at).strftime("%Y-%m-%d %H:%M")
    unread_count = Notification.objects.filter(
        recipient_id=notification.recipient_id,
        is_read=False,
    ).count()
    
    group_name = notification_group_name(notification.recipient_id)
    logger.info(f"Pushing notification {notification.id} to group '{group_name}' for user {notification.recipient_id}")
    
    return send_group_event(
        channel_layer=channel_layer,
        group_name=group_name,
        event={
            "type": "notification.message",
            "id": notification.id,
            "title": notification.title,
            "message": notification.message,
            "link": notification.link or "",
            "created_at": created_at,
            "unread_count": unread_count,
        },
        event_name="notification.message",
        object_id=notification.id,
    )
