import logging

from channels.layers import get_channel_layer
from django.core.cache import cache
from django.utils import timezone

from common.realtime import send_group_event

logger = logging.getLogger(__name__)

PRESENCE_TTL_SECONDS = 180


def notification_group_name(user_id):
    return f"notifications_{user_id}"


def presence_cache_key(user_id):
    return f"presence:user:{user_id}"


def broadcast_to_group(group_name, event):
    channel_layer = get_channel_layer()
    return send_group_event(
        channel_layer=channel_layer,
        group_name=group_name,
        event=event,
        event_name=event.get("type", "unknown"),
    )


def mark_user_seen(user_id, *, now=None):
    """
    Store short-lived presence in cache. The database last_activity field remains
    the durable fallback; cache presence is the scalable online-status path.
    """
    now = now or timezone.now()
    cache.set(
        presence_cache_key(user_id),
        now.isoformat(),
        timeout=PRESENCE_TTL_SECONDS,
    )
    return now


def get_cached_last_seen(user_id):
    return cache.get(presence_cache_key(user_id))


def is_user_online(user_id):
    return get_cached_last_seen(user_id) is not None
