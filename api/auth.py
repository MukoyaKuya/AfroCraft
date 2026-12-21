"""
JWT authentication for Ujuzi.Space REST API.

Provides:
- Short-lived access tokens (default 15 min) for API requests
- Long-lived refresh tokens (default 7 days) for obtaining new access tokens
- Token blacklisting via Django cache (Redis in production) for logout/revocation
- Audit logging for all token lifecycle events
- Standard JWT claims: iat, jti, sub, token_type, exp
"""

import datetime
import logging
import os
import uuid

import jwt
from django.contrib.auth import get_user_model
from django.core.cache import cache
from ninja.security import HttpBearer

from security.audit_service import AuditService

logger = logging.getLogger(__name__)
User = get_user_model()

# ── Configuration ──────────────────────────────────────────────────────────

# JWT signing key - MUST be set in production for security
# In development, falls back to Django SECRET_KEY for convenience
# Note: This is a module-level variable that will be resolved at first use
JWT_SECRET = None  # Will be set on first access via _get_jwt_secret()
JWT_ALGORITHM = "HS256"


def _get_jwt_secret() -> str:
    """Get JWT secret, resolving it lazily to avoid circular import issues."""
    global JWT_SECRET
    if JWT_SECRET is not None:
        return JWT_SECRET

    _jwt_signing_key = os.environ.get("JWT_SIGNING_KEY")
    if _jwt_signing_key:
        JWT_SECRET = _jwt_signing_key
    else:
        # Only allow fallback to SECRET_KEY in development
        # Check if we're in DEBUG mode by checking the environment variable
        debug_mode = os.environ.get("DEBUG", "False").lower() in {"1", "true", "yes", "on"}
        if debug_mode:
            # Import settings only when needed to avoid circular imports
            from django.conf import settings as django_settings

            JWT_SECRET = django_settings.SECRET_KEY
        else:
            raise ValueError(
                "JWT_SIGNING_KEY environment variable is required in production. "
                "Generate with: python -c 'import secrets; print(secrets.token_hex(64))'"
            )

    assert JWT_SECRET is not None
    return JWT_SECRET

_ACCESS_TOKEN_MINUTES = int(os.environ.get("JWT_ACCESS_TOKEN_MINUTES", "30"))
_ACCESS_TOKEN_DELTA = datetime.timedelta(minutes=_ACCESS_TOKEN_MINUTES)

_REFRESH_TOKEN_DAYS = int(os.environ.get("JWT_REFRESH_TOKEN_DAYS", "7"))
_REFRESH_TOKEN_DELTA = datetime.timedelta(days=_REFRESH_TOKEN_DAYS)

# Cache prefix for blacklisted tokens — keys are ``token_blacklist:{jti}``.
_BLACKLIST_CACHE_PREFIX = "token_blacklist:"


# ── Token Creation ─────────────────────────────────────────────────────────

def _create_token(user, token_type: str, expiration_delta: datetime.timedelta) -> str:
    """Build and sign a JWT with standard claims."""
    now = datetime.datetime.now(datetime.UTC)
    jti = uuid.uuid4().hex

    payload = {
        "jti": jti,
        "sub": str(user.id),
        "user_id": user.id,       # kept for backward compat
        "username": user.username,
        "role": user.role,
        "token_type": token_type,
        "iat": now,
        "exp": now + expiration_delta,
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=JWT_ALGORITHM)


def create_access_token(user) -> str:
    """Create a short-lived access token (default 30 min) for API requests."""
    return _create_token(user, "access", _ACCESS_TOKEN_DELTA)


def create_refresh_token(user) -> str:
    """Create a long-lived refresh token (default 7 days)."""
    return _create_token(user, "refresh", _REFRESH_TOKEN_DELTA)


def generate_token(user) -> str:
    """
    Legacy convenience wrapper that creates an access token.

    Retained for backward compat. New callers should use ``create_access_token``
    or ``create_refresh_token`` directly.
    """
    return create_access_token(user)


# ── Token Verification ─────────────────────────────────────────────────────

def _decode_token(token: str) -> dict | None:
    """Decode and validate a JWT.  Returns payload dict or ``None`` on failure."""
    try:
        return jwt.decode(token, _get_jwt_secret(), algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError:
        logger.debug("JWT expired")
        return None
    except jwt.InvalidTokenError as exc:
        logger.debug("JWT invalid: %s", exc)
        return None


def _is_blacklisted(jti: str) -> bool:
    """Return ``True`` if the token identified by *jti* has been revoked."""
    return cache.get(f"{_BLACKLIST_CACHE_PREFIX}{jti}") is not None


def verify_token(token: str, expected_type: str = "access") -> dict | None:
    """
    Verify a JWT and return its payload.

    Checks signature, expiry, token type, and blacklist status.  Returns the
    decoded payload dict on success or ``None`` on failure.
    """
    payload = _decode_token(token)
    if payload is None:
        return None
    if payload.get("token_type") != expected_type:
        logger.debug("JWT type mismatch: expected=%s got=%s", expected_type, payload.get("token_type"))
        return None
    if _is_blacklisted(payload["jti"]):
        logger.debug("JWT has been revoked (jti=%s)", payload["jti"])
        return None
    return payload


# ── Token Blacklisting ─────────────────────────────────────────────────────

def blacklist_token(token: str) -> bool:
    """
    Revoke a token so it can no longer be used.

    Stores the ``jti`` in the cache with a TTL matching the token's remaining
    lifetime.  Returns ``True`` on success, ``False`` if the token was invalid.
    """
    payload = _decode_token(token)
    if payload is None:
        return False

    jti = payload["jti"]
    exp_ts = payload["exp"]
    now_ts = datetime.datetime.now(datetime.UTC).timestamp()
    remaining_seconds = max(int(exp_ts - now_ts), 60)  # minimum 60 s

    cache.set(f"{_BLACKLIST_CACHE_PREFIX}{jti}", "revoked", timeout=remaining_seconds)
    logger.info("Token blacklisted jti=%s remaining_seconds=%d", jti, remaining_seconds)
    return True


def refresh_access_token(refresh_token: str) -> dict[str, str] | None:
    """
    Validate a refresh token and return a new access + refresh token pair.

    If the refresh token is valid and not blacklisted, it is blacklisted
    (rotation) and a fresh access token **and** refresh token are returned.
    Returns ``None`` on failure.
    """
    payload = verify_token(refresh_token, expected_type="refresh")
    if payload is None:
        return None

    # Rotate: blacklist the used refresh token so it cannot be reused.
    blacklist_token(refresh_token)

    user_id = payload.get("user_id")
    if not user_id:
        return None

    try:
        user = User.objects.get(pk=user_id, is_active=True)
    except User.DoesNotExist:
        return None

    return {
        "access_token": create_access_token(user),
        "refresh_token": create_refresh_token(user),
    }


# ── Auth Backend ───────────────────────────────────────────────────────────

def _log_auth_event(request, user, action: str, details: dict | None = None) -> None:
    """Safely log an auth-related audit event."""
    try:
        AuditService.log_action(
            request=request,
            action=action,
            resource_type="Auth",
            resource_id=str(user.id) if user else "anonymous",
            details=details or {},
            level="info",
        )
    except Exception:
        logger.exception("Failed to log auth audit event")


class JWTAuth(HttpBearer):
    """JWT Bearer authentication for Django Ninja.

    Validates access tokens on every request, logs authentication failures,
    and sets ``request.auth`` to the authenticated ``User`` instance.
    """

    def authenticate(self, request, token):
        payload = verify_token(token, expected_type="access")
        if payload is None:
            return None

        user_id = payload.get("user_id")
        if not user_id:
            return None

        try:
            user = User.objects.get(pk=user_id)
        except User.DoesNotExist:
            _log_auth_event(request, None, "login_failed", {"reason": "user_not_found", "user_id": user_id})
            return None

        if not user.is_active:
            _log_auth_event(request, user, "login_failed", {"reason": "account_inactive"})
            return None

        return user
