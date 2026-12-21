import logging

from channels.layers import get_channel_layer
from django.utils import timezone

from common.realtime import send_group_event
from community.notifications import create_notification
from messaging.models import Message
from messaging.permissions import can_message_user

logger = logging.getLogger(__name__)


def chat_group_name(user_id, partner_id):
    low, high = min(int(user_id), int(partner_id)), max(int(user_id), int(partner_id))
    return f"chat_{low}_{high}"


def serialize_chat_message(message):
    return {
        "message_id": message.id,
        "content": message.content,
        "sender_id": message.sender_id,
        "sender_name": message.sender.get_full_name() or message.sender.username,
        "created_at": timezone.localtime(message.created_at).strftime("%Y-%m-%d %H:%M:%S"),
    }


def broadcast_chat_message(message):
    channel_layer = get_channel_layer()
    return send_group_event(
        channel_layer=channel_layer,
        group_name=chat_group_name(message.sender_id, message.recipient_id),
        event={
            "type": "chat.message",
            **serialize_chat_message(message),
        },
        event_name="chat.message",
        object_id=message.id,
    )


def create_message_notification(message):
    return create_notification(
        recipient=message.recipient,
        title="New Message",
        message=f"New message from {message.sender.get_full_name() or message.sender.username}",
        link=f"/messages/{message.sender_id}/",
    )


def create_chat_message(sender, recipient, content):
    if not can_message_user(sender, recipient):
        from django.core.exceptions import PermissionDenied

        raise PermissionDenied("You are not allowed to message this user.")

    return Message.objects.create(
        sender=sender,
        recipient=recipient,
        content=content,
    )
