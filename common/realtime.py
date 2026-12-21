"""Observable, test-friendly Channels broadcast helpers."""

import logging

from asgiref.sync import async_to_sync
from django.conf import settings

from common.observability import increment_counter

logger = logging.getLogger(__name__)


def realtime_log_failures():
    return getattr(settings, "REALTIME_LOG_FAILURES", not settings.DEBUG)


def realtime_push_enabled():
    return getattr(settings, "REALTIME_PUSH_ENABLED", True)


def send_group_event(*, channel_layer, group_name, event, event_name, object_id=None):
    """Send a Channels group event with counters and fail-soft logging."""
    tags = {"event": event_name}

    if not realtime_push_enabled():
        increment_counter("realtime.skipped", tags=tags)
        logger.debug("Realtime push disabled for event=%s object_id=%s", event_name, object_id)
        return False

    if not channel_layer:
        increment_counter("realtime.unavailable", tags=tags)
        logger.debug("Realtime channel layer unavailable for event=%s object_id=%s", event_name, object_id)
        return False

    try:
        logger.info(f"Sending {event_name} to group '{group_name}' (object_id={object_id})")
        async_to_sync(channel_layer.group_send)(group_name, event)
        logger.info(f"Successfully sent {event_name} to group '{group_name}'")
    except Exception as exc:
        increment_counter("realtime.failed", tags=tags)
        log = logger.warning if realtime_log_failures() else logger.debug
        log(
            "Realtime broadcast failed event=%s group=%s object_id=%s error=%s",
            event_name,
            group_name,
            object_id,
            exc,
        )
        return False

    increment_counter("realtime.sent", tags=tags)
    return True
