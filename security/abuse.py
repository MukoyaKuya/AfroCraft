"""Abuse / burst mitigation helpers (soft 429 + temporary IP blocks)."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.http import HttpResponse
from django.utils import timezone

logger = logging.getLogger("security")

# Loopback must never be auto-blocked (breaks local/dev and many health probes).
_LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost", "0.0.0.0"})


def abuse_throttle_enabled() -> bool:
    return bool(getattr(settings, "ABUSE_THROTTLE_ENABLED", not settings.DEBUG))


def abuse_exempt_path(path: str) -> bool:
    prefixes = getattr(
        settings,
        "ABUSE_EXEMPT_PREFIXES",
        (
            "/static/",
            "/media/",
            "/favicon.ico",
            "/webhooks/",
            "/health",
            "/flower/",
        ),
    )
    return any(path.startswith(prefix) for prefix in prefixes)


def soft_limit() -> int:
    return int(getattr(settings, "ABUSE_SOFT_LIMIT", 60))


def hard_limit() -> int:
    return int(getattr(settings, "ABUSE_HARD_LIMIT", 120))


def block_minutes() -> int:
    return int(getattr(settings, "ABUSE_BLOCK_MINUTES", 15))


def window_seconds() -> int:
    return int(getattr(settings, "ABUSE_WINDOW_SECONDS", 10))


def is_loopback_ip(ip: str) -> bool:
    return (ip or "").strip() in _LOOPBACK


def record_request_burst(ip: str) -> int:
    """
    Record one request and return a concurrency-safe weighted sliding-window estimate.

    Two atomic cache counters avoid serializing an ever-growing timestamp list
    on every request. Weighting the previous fixed bucket by its remaining
    overlap smooths the bucket boundary while keeping the operation O(1).
    """
    if not ip or is_loopback_ip(ip):
        return 0

    window = max(window_seconds(), 1)
    now = timezone.now().timestamp()
    bucket = int(now // window)
    current_key = f"security:request_count:{ip}:{bucket}"
    previous_key = f"security:request_count:{ip}:{bucket - 1}"

    cache.add(current_key, 0, timeout=window * 2 + 1)
    current_count = cache.incr(current_key)
    previous_count = cache.get(previous_key, 0)
    overlap = 1 - ((now % window) / window)
    return current_count + int(previous_count * overlap)


def temp_block_ip(ip: str, *, reason: str) -> bool:
    """
    Create or extend an active temporary BlockedIP. Returns True if a block was applied.
    Never blocks loopback. Safe to call repeatedly.
    """
    from security.models import BlockedIP

    if not ip or is_loopback_ip(ip):
        return False

    until = timezone.now() + timedelta(minutes=block_minutes())
    existing = BlockedIP.objects.filter(ip_address=ip, is_active=True).first()
    if existing:
        # Extend (don't shorten) an existing temporary block; leave permanent alone.
        if existing.blocked_until is None:
            return True
        if existing.blocked_until < until:
            existing.blocked_until = until
            existing.reason = reason[:255]
            existing.save(update_fields=["blocked_until", "reason"])
    else:
        BlockedIP.objects.create(
            ip_address=ip,
            reason=reason[:255],
            blocked_until=until,
            is_active=True,
        )

    cache_key = f"ip_blocked_{ip}"
    cache.set(cache_key, True, timeout=max(block_minutes() * 60, 60))
    logger.warning("Temporary IP block applied | IP: %s | Reason: %s", ip, reason)
    return True


def too_many_requests_response() -> HttpResponse:
    response = HttpResponse(
        "Too Many Requests. Please slow down and try again shortly.",
        status=429,
        content_type="text/plain; charset=utf-8",
    )
    response["Retry-After"] = str(window_seconds())
    return response
