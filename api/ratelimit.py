"""
Rate limiting decorators for Django Ninja API endpoints.

Wraps ``django-ratelimit`` to work correctly with Ninja's auth
(``request.auth`` instead of ``request.user``) and raises
:class:`api.errors.APIHttpError` instead of Django's ``Ratelimited``
exception so the response follows the standard error envelope.
"""

import logging
from functools import wraps

from django.conf import settings
from django_ratelimit.core import is_ratelimited

from api.errors import APIHttpError, ErrorCode
from common.client_ip import get_client_ip

logger = logging.getLogger(__name__)


# ── Key helpers ───────────────────────────────────────────────────────────


def _ip_key(request) -> str:
    """Return the client IP for rate-limit keying."""
    return get_client_ip(request, default="unknown")


def _user_key(request) -> str:
    """
    Return a stable key for the authenticated user.

    Uses ``request.auth`` (set by Ninja's ``JWTAuth``) when available,
    falling back to the client IP for unauthenticated requests.
    """
    auth = getattr(request, "auth", None)
    if auth and hasattr(auth, "pk") and auth.pk:
        return f"user_{auth.pk}"
    return _ip_key(request)


# ── Decorator ─────────────────────────────────────────────────────────────


def api_rate_limit(key: str = "ip", rate: str = "30/m", method: str = "POST"):
    """
    Rate-limit a Ninja API endpoint.

    Parameters
    ----------
    key : str
        ``"ip"`` (default) — key on client IP.
        ``"user"`` — key on ``request.auth`` (Ninja's authenticated user).
        Any other value is passed through to ``django-ratelimit`` as-is.
    rate : str
        Rate string understood by django-ratelimit, e.g. ``"5/m"``,
        ``"10/h"``, ``"100/d"``.
    method : str
        HTTP method to limit (default ``"POST"``). Use ``"ALL"`` to
        cover all methods.

    Raises
    ------
    APIHttpError(429)
        If the caller has exceeded the allowed rate, with error code
        ``TOO_MANY_REQUESTS``.
    """
    key_fn = {"ip": _ip_key, "user": _user_key}.get(key, key)

    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            # Skip rate limiting in DEBUG mode for easier local development.
            if settings.DEBUG:
                return fn(request, *args, **kwargs)

            if is_ratelimited(
                request=request,
                fn=fn,
                key=key_fn,
                rate=rate,
                method=method,
                increment=True,
            ):
                _log_rate_limit(request, rate)
                raise APIHttpError(
                    429,
                    f"Too many requests. Rate limit: {rate}. Please try again later.",
                    error_code=ErrorCode.TOO_MANY_REQUESTS,
                )

            return fn(request, *args, **kwargs)

        return wrapped

    return decorator


# ── Logging ───────────────────────────────────────────────────────────────


def _log_rate_limit(request, rate: str) -> None:
    """Log a rate-limit event for monitoring and debugging."""
    auth = getattr(request, "auth", None)
    user_id = auth.pk if auth and hasattr(auth, "pk") else "anonymous"
    ip = _ip_key(request)
    path = request.path
    logger.warning(
        "Rate limit hit | user=%s ip=%s path=%s rate=%s",
        user_id,
        ip,
        path,
        rate,
    )
