import json
import logging

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer

logger = logging.getLogger(__name__)


class VideoConsultConsumer(AsyncWebsocketConsumer):
    """
    WebSocket consumer for WebRTC video consulting room signaling.
    Routes WebRTC SDP offer, answer, and ICE candidates between room participants.
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or not user.is_authenticated:
            await self.close(code=4001)
            return

        self.workroom_id = self.scope["url_route"]["kwargs"]["workroom_id"]
        self.group_name = f"videoconsult_{self.workroom_id}"

        has_access = await self.verify_workroom_access(user, self.workroom_id)
        if not has_access:
            await self.close(code=4003)
            return

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()
        logger.info("[WS] VideoConsultConsumer connected: user=%s, group=%s", user.pk, self.group_name)

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        user = self.scope["user"]
        await self.channel_layer.group_send(
            self.group_name,
            {
                "type": "video.signal",
                "sender_id": user.pk,
                "signal": data,
            },
        )

    async def video_signal(self, event):
        sender_id = event["sender_id"]
        user = self.scope["user"]

        if user.pk != sender_id:
            await self.send(text_data=json.dumps(event["signal"]))

    @database_sync_to_async
    def verify_workroom_access(self, user, workroom_id):
        try:
            from workrooms.models import WorkRoom

            workroom = WorkRoom.objects.get(pk=workroom_id)
            return user.pk == workroom.client_id or user.pk == workroom.creator_id
        except Exception:
            return False
