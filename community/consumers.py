import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

from common.websocket_abuse import allow_ws_connect, release_ws_connect
from community.realtime import mark_user_seen, notification_group_name
from community.skillhub_feed import SKILLHUB_FEED_GROUP

logger = logging.getLogger(__name__)


class NotificationConsumer(AsyncWebsocketConsumer):
    """
    Pushes new notifications to the connected user.
    Each user has their own group: notifications_<user_id>.
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        await self.mark_seen(user.pk)
        self.group_name = notification_group_name(user.pk)
        logger.info(f"User {user.id} ({user.username}) connecting to notification group '{self.group_name}'")
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info(f"User {user.id} accepted to group '{self.group_name}'")

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        pass

    async def notification_message(self, event):
        """
        Broadcast when a new notification is created.
        Triggered from community/notifications.py when push_notification() completes.
        """
        logger.info(f"notification_message() called with event: {event}")
        await self.send(
            text_data=json.dumps(
                {
                    "type": "notification",
                    "id": event.get("id"),
                    "title": event.get("title", ""),
                    "message": event.get("message", ""),
                    "link": event.get("link", ""),
                    "created_at": event.get("created_at", ""),
                    "unread_count": event.get("unread_count"),
                }
            )
        )
        logger.info("notification_message() sent to client")

    @database_sync_to_async
    def mark_seen(self, user_id):
        mark_user_seen(user_id)


class SkillHubFeedConsumer(AsyncWebsocketConsumer):
    """
    Public live feed events for SkillHub.
    Sends lightweight post-created events; clients fetch personalized HTML over HTTP.
    """

    CHANNEL = "skillhub"

    async def connect(self):
        if not await allow_ws_connect(self.scope, self.CHANNEL):
            await self.close(code=1013)  # Try Again Later
            return
        self._ws_capped = True
        self.group_name = SKILLHUB_FEED_GROUP
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        if getattr(self, "_ws_capped", False):
            await release_ws_connect(self.scope, self.CHANNEL)
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        if data.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    async def hub_post_created(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "post.created",
                    "id": event.get("id"),
                    "author_id": event.get("author_id"),
                    "skill_category": event.get("skill_category", ""),
                    "is_repost": event.get("is_repost", False),
                    "created_at": event.get("created_at", ""),
                }
            )
        )

    async def hub_post_like_updated(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "post.like_updated",
                    "id": event.get("id"),
                    "voter_id": event.get("voter_id"),
                    "voted": event.get("voted", False),
                    "like_count": event.get("like_count", 0),
                }
            )
        )

    async def hub_post_comment_updated(self, event):
        await self.send(
            text_data=json.dumps(
                {
                    "type": "post.comment_updated",
                    "id": event.get("id"),
                    "comment_count": event.get("comment_count", 0),
                }
            )
        )
