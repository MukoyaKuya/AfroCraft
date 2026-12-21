from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings

from common.domain_events import DomainEvent, publish
from common.observability import counter_key
from common.realtime import send_group_event
from community.models import Notification
from users.models import User


class FakeChannelLayer:
    def __init__(self):
        self.sent = []

    async def group_send(self, group, message):
        self.sent.append((group, message))


class RealtimeObservabilityTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_send_group_event_records_success_counter(self):
        layer = FakeChannelLayer()

        sent = send_group_event(
            channel_layer=layer,
            group_name="notifications_1",
            event={"type": "notification.message", "id": 1},
            event_name="notification.message",
            object_id=1,
        )

        self.assertTrue(sent)
        self.assertEqual(layer.sent, [("notifications_1", {"type": "notification.message", "id": 1})])
        self.assertEqual(
            cache.get(counter_key("realtime.sent", {"event": "notification.message"})),
            1,
        )

    @override_settings(REALTIME_PUSH_ENABLED=False)
    def test_send_group_event_can_be_disabled_for_test_isolation(self):
        layer = FakeChannelLayer()

        sent = send_group_event(
            channel_layer=layer,
            group_name="notifications_1",
            event={"type": "notification.message", "id": 1},
            event_name="notification.message",
            object_id=1,
        )

        self.assertFalse(sent)
        self.assertEqual(layer.sent, [])
        self.assertEqual(
            cache.get(counter_key("realtime.skipped", {"event": "notification.message"})),
            1,
        )


class DomainEventTests(TestCase):
    def setUp(self):
        import community.events  # noqa: F401

        self.user = User.objects.create_user(
            username="event_recipient",
            email="event-recipient@example.com",
            password="StrongPass123!",
        )

    def test_notification_requested_event_creates_notification(self):
        publish(
            DomainEvent(
                type="notification.requested",
                source="test",
                payload={
                    "recipient_id": self.user.id,
                    "title": "Domain Event",
                    "message": "Created through event dispatch.",
                    "link": "/dashboard/",
                },
            )
        )

        notification = Notification.objects.get(recipient=self.user)
        self.assertEqual(notification.title, "Domain Event")
        self.assertEqual(notification.message, "Created through event dispatch.")
        self.assertEqual(notification.link, "/dashboard/")
