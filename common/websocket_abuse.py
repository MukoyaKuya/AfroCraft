"""WebSocket connection-cap helpers (IP-scoped, cache-backed)."""

from __future__ import annotations

import logging

from asgiref.sync import sync_to_async
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger("security")


def _max_connections() -> int:
    return int(getattr(settings, "WS_MAX_CONNECTIONS_PER_IP", 20))


def _ttl_seconds() -> int:
    return int(getattr(settings, "WS_CONNECTION_TTL_SECONDS", 3600))


def _client_ip_from_scope(scope) -> str:
    headers = dict(scope.get("headers") or [])
    # Prefer X-Forwarded-For only when a proxy already sits in front (set by Caddy).
    forwarded = headers.get(b"x-forwarded-for", b"").decode("latin1").strip()
    if forwarded:
        return forwarded.split(",")[0].strip() or "0.0.0.0"
    client = scope.get("client")
    if client and client[0]:
        return client[0]
    return "0.0.0.0"


def _cache_key(ip: str, channel: str) -> str:
    return f"ws:conn:{channel}:{ip}"


def register_ws_connection(ip: str, channel: str) -> bool:
    """
    Try to register a new WS connection for ``ip`` on ``channel``.
    Returns False if the per-IP cap is exceeded.
    """
    if not getattr(settings, "WS_CONNECTION_CAP_ENABLED", not settings.DEBUG):
        return True
    if ip in {"127.0.0.1", "::1", "0.0.0.0"}:
        return True

    key = _cache_key(ip, channel)
    count = cache.get(key, 0)
    if count >= _max_connections():
        logger.warning(
            "WebSocket connection cap exceeded | channel=%s ip=%s count=%s",
            channel,
            ip,
            count,
        )
        return False
    cache.set(key, count + 1, timeout=_ttl_seconds())
    return True


def release_ws_connection(ip: str, channel: str) -> None:
    if not getattr(settings, "WS_CONNECTION_CAP_ENABLED", not settings.DEBUG):
        return
    key = _cache_key(ip, channel)
    count = cache.get(key, 0)
    if count <= 1:
        cache.delete(key)
    else:
        cache.set(key, count - 1, timeout=_ttl_seconds())


async def allow_ws_connect(scope, channel: str) -> bool:
    ip = _client_ip_from_scope(scope)
    return await sync_to_async(register_ws_connection, thread_sensitive=True)(ip, channel)


async def release_ws_connect(scope, channel: str) -> None:
    ip = _client_ip_from_scope(scope)
    await sync_to_async(release_ws_connection, thread_sensitive=True)(ip, channel)
