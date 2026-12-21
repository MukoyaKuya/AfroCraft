import json

from channels.generic.websocket import AsyncWebsocketConsumer

from common.websocket_abuse import allow_ws_connect, release_ws_connect


class JobBoardConsumer(AsyncWebsocketConsumer):
    """
    Broadcasts real-time updates for the job board.
    - New jobs posted
    - Job status changes
    - Job rejections/visibility changes
    
    Clients join the 'jobboard' group when they connect.
    """

    CHANNEL = "jobboard"

    async def connect(self):
        """User connects to the job board WebSocket."""
        if not await allow_ws_connect(self.scope, self.CHANNEL):
            await self.close(code=1013)
            return
        self._ws_capped = True
        self.group_name = "jobboard"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, close_code):
        """User disconnects from job board."""
        if getattr(self, "_ws_capped", False):
            await release_ws_connect(self.scope, self.CHANNEL)
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive(self, text_data):
        """Handle incoming messages (heartbeat/ping)."""
        try:
            data = json.loads(text_data)
            if data.get("type") == "ping":
                await self.send(text_data=json.dumps({"type": "pong"}))
        except json.JSONDecodeError:
            pass

    async def job_posted(self, event):
        """
        Broadcast when a new job is posted.
        Triggered from jobs/services.py when create_job() completes.
        """
        await self.send(
            text_data=json.dumps(
                {
                    "type": "job.posted",
                    "job_id": event.get("job_id"),
                    "title": event.get("title", ""),
                    "skill_category": event.get("skill_category", ""),
                    "urgency": event.get("urgency", ""),
                    "created_at": event.get("created_at", ""),
                }
            )
        )

    async def job_removed(self, event):
        """Broadcast when a job is cancelled/removed from the open board."""
        await self.send(
            text_data=json.dumps(
                {
                    "type": "job.removed",
                    "job_id": event.get("job_id"),
                    "status": event.get("status", ""),
                    "title": event.get("title", ""),
                }
            )
        )
