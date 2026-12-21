from contextlib import suppress

from django.contrib.auth import authenticate, get_user_model
from ninja import Router

from api.auth import (
    _ACCESS_TOKEN_MINUTES,
    JWTAuth,
    blacklist_token,
    create_access_token,
    create_refresh_token,
    refresh_access_token,
)
from api.errors import APIHttpError, ErrorCode
from api.ratelimit import api_rate_limit
from api.schemas import (
    LoginInput,
    LogoutInput,
    LogoutOutput,
    TokenOutput,
    TokenPairOutput,
    TokenRefreshInput,
    TokenRefreshOutput,
    UserProfileOutput,
)
from security.audit_service import AuditService

User = get_user_model()
router = Router()


def _log(request, action: str, user=None, details: dict | None = None):
    """Safely log an auth-related audit event via AuditService."""
    level = "info" if "failed" not in action else "warning"
    with suppress(Exception):
        AuditService.log_action(
            request=request,
            action=action,
            resource_type="Auth",
            resource_id=str(user.id) if user else "anonymous",
            details=details or {},
            level=level,
            user=user,
        )


# ── Login ──────────────────────────────────────────────────────────────────


@router.post("/login/", response=TokenPairOutput)
@api_rate_limit(key="ip", rate="5/m")
def login(request, payload: LoginInput):
    """
    Authenticate credentials and return a token pair (access + refresh).

    The *access token* is short-lived (default 30 min) and should be sent
    as a ``Bearer`` header on subsequent requests.  The *refresh token*
    lives longer (default 7 days) and must be stored securely by the client.
    """
    username_or_email = payload.username_or_email

    # Resolve username from email if needed
    if "@" in username_or_email:
        try:
            user_obj = User.objects.get(email=username_or_email)
            username = user_obj.username
        except User.DoesNotExist:
            username = username_or_email
    else:
        username = username_or_email

    user = authenticate(username=username, password=payload.password)
    if not user:
        _log(request, "login_failed", details={"username_or_email": username_or_email})
        raise APIHttpError(401, "Invalid credentials", error_code=ErrorCode.AUTH_INVALID_CREDENTIALS)

    if not user.is_active:
        _log(request, "login_failed", user=user, details={"reason": "account_inactive"})
        raise APIHttpError(401, "Account is inactive", error_code=ErrorCode.AUTH_ACCOUNT_INACTIVE)

    access_token = create_access_token(user)
    refresh_token = create_refresh_token(user)
    expires_in = _ACCESS_TOKEN_MINUTES * 60

    _log(request, "login", user=user)

    return TokenPairOutput(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="Bearer",
        expires_in=expires_in,
        username=user.username,
        role=user.role,
    )


# ── Legacy login (returns single token for backward compat) ────────────────


@router.post("/login/legacy/", response=TokenOutput)
@api_rate_limit(key="ip", rate="5/m")
def login_legacy(request, payload: LoginInput):
    """
    Legacy login endpoint — returns a single access token.

    Prefer the ``/login/`` endpoint which returns a full token pair
    (access + refresh) for better security posture.
    """
    username_or_email = payload.username_or_email

    if "@" in username_or_email:
        try:
            user_obj = User.objects.get(email=username_or_email)
            username = user_obj.username
        except User.DoesNotExist:
            username = username_or_email
    else:
        username = username_or_email

    user = authenticate(username=username, password=payload.password)
    if not user:
        _log(request, "login_failed", details={"username_or_email": username_or_email})
        raise APIHttpError(401, "Invalid credentials", error_code=ErrorCode.AUTH_INVALID_CREDENTIALS)

    token = create_access_token(user)
    _log(request, "login", user=user)
    return {"token": token, "username": user.username, "role": user.role}


# ── Refresh ────────────────────────────────────────────────────────────────


@router.post("/refresh/", response=TokenRefreshOutput)
@api_rate_limit(key="user", rate="10/m")
def refresh(request, payload: TokenRefreshInput):
    """
    Exchange a valid refresh token for a new access + refresh token pair.

    The old refresh token is rotated (blacklisted) as part of this call
    to prevent replay attacks. Clients must store the new refresh token.
    """
    tokens = refresh_access_token(payload.refresh_token)
    if tokens is None:
        raise APIHttpError(401, "Invalid or expired refresh token", error_code=ErrorCode.AUTH_TOKEN_EXPIRED)

    return TokenRefreshOutput(
        access_token=tokens["access_token"],
        refresh_token=tokens["refresh_token"],
        token_type="Bearer",
        expires_in=_ACCESS_TOKEN_MINUTES * 60,
    )


# ── Logout ─────────────────────────────────────────────────────────────────


@router.post("/logout/", response=LogoutOutput, auth=JWTAuth())
def logout(request, payload: LogoutInput):
    """
    Logout by blacklisting the current access token.

    Optionally also blacklists the refresh token if provided.  After
    logout, the tokens can no longer be used.
    """
    user = request.auth
    blacklisted = 0

    if blacklist_token(payload.access_token):
        blacklisted += 1

    if payload.refresh_token and blacklist_token(payload.refresh_token):
        blacklisted += 1

    _log(request, "logout", user=user, details={"tokens_blacklisted": blacklisted})
    return LogoutOutput(message=f"Logged out successfully ({blacklisted} token(s) revoked)")


# ── Profile ────────────────────────────────────────────────────────────────


@router.get("/me/", auth=JWTAuth(), response=UserProfileOutput)
def get_me(request):
    """Retrieve details of the currently authenticated user."""
    user = request.auth
    return user
