import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from messaging.services import chat_group_name, serialize_chat_message

logger = logging.getLogger(__name__)


class ChatConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for 1-on-1 chat between two authorized users.
    Group name: chat_<min_id>_<max_id> (prevents duplicate rooms).
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        partner_id = self.scope["url_route"]["kwargs"]["user_id"]
        user_id = user.pk
        has_access = await self.verify_chat_access(user_id, partner_id)
        if not has_access:
            await self.close(code=4003)
            return

        self.group_name = chat_group_name(user_id, partner_id)
        self.partner_id = int(partner_id)

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info("[WS] ChatConsumer connected: user=%s, group=%s", user_id, self.group_name)

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        content = data.get("content", "").strip()
        if not content:
            return

        user = self.scope["user"]
        message = await self.save_message(user, self.partner_id, content)
        if not message:
            return

        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "chat.message",
                "message_id": message["message_id"],
                "content": content,
                "sender_id": user.pk,
                "sender_name": user.get_full_name() or user.username,
                "created_at": message["created_at"],
            },
        )
        await self.push_notification_to_user(self.partner_id, user, content)

    async def chat_message(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "message",
                    "message_id": event["message_id"],
                    "content": event["content"],
                    "sender_id": event["sender_id"],
                    "sender_name": event["sender_name"],
                    "created_at": event["created_at"],
                }
            )
        )

    @database_sync_to_async
    def verify_chat_access(self, user_id, partner_id):
        try:
            from messaging.permissions import can_message_user
            from users.models import User

            user = User.objects.get(pk=user_id)
            partner = User.objects.get(pk=partner_id)
            return can_message_user(user, partner)
        except Exception:
            logger.exception("[WS] chat authorization check failed")
            return False

    @database_sync_to_async
    def save_message(self, sender, recipient_id, content):
        try:
            from messaging.services import create_chat_message
            from users.models import User

            recipient = User.objects.get(pk=recipient_id)
            msg = create_chat_message(sender, recipient, content)
            return serialize_chat_message(msg)
        except Exception as exc:
            logger.error("[WS] save_message error: %s", exc)
            return None

    @database_sync_to_async
    def push_notification_to_user(self, recipient_id, sender, preview):
        try:
            from community.notifications import create_notification
            from users.models import User

            recipient = User.objects.get(pk=recipient_id)
            create_notification(
                recipient=recipient,
                title="New Message",
                message=f"New message from {sender.get_full_name() or sender.username}: {preview[:60]}",
                link=f"/messages/{sender.pk}/",
            )
        except Exception as exc:
            logger.error("[WS] Notification push error: %s", exc)
