"""
Standardized API error envelope for Ujuzi.Space REST API.

Provides:
- ``ErrorCode`` constants (one per error condition)
- ``APIHttpError`` — a subclass of Ninja's ``HttpError`` that carries
  ``error_code`` and optional ``details``
- ``ErrorResponse`` schema — the envelope returned to the client
- ``get_request_id`` — extract the request ID from a request object
- Helper to build the error dict used by exception handlers
"""

from typing import Any

from ninja.errors import HttpError

# ── Error Codes ────────────────────────────────────────────────────────────


class ErrorCode:
    """Canonical error codes for Ujuzi.Space API responses.

    Convention: ``{DOMAIN}_{REASON}`` — all uppercase, snake_case.
    """

    # ── Auth (AUTH_*) ─────────────────────────────────────────────────────
    AUTH_INVALID_CREDENTIALS = "AUTH_INVALID_CREDENTIALS"
    AUTH_ACCOUNT_INACTIVE = "AUTH_ACCOUNT_INACTIVE"
    AUTH_TOKEN_EXPIRED = "AUTH_TOKEN_EXPIRED"
    AUTH_TOKEN_INVALID = "AUTH_TOKEN_INVALID"
    AUTH_TOKEN_BLACKLISTED = "AUTH_TOKEN_BLACKLISTED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"

    # ── Permissions (PERMISSION_*) ────────────────────────────────────────
    PERMISSION_DENIED = "PERMISSION_DENIED"
    PERMISSION_CLIENT_ONLY = "PERMISSION_CLIENT_ONLY"
    PERMISSION_CREATOR_ONLY = "PERMISSION_CREATOR_ONLY"

    # ── Validation (VALIDATION_*) ─────────────────────────────────────────
    VALIDATION_ERROR = "VALIDATION_ERROR"
    VALIDATION_MISSING_FIELD = "VALIDATION_MISSING_FIELD"
    VALIDATION_INVALID_INPUT = "VALIDATION_INVALID_INPUT"
    VALIDATION_UNAVAILABLE_SLOT = "VALIDATION_UNAVAILABLE_SLOT"

    # ── Not Found (NOT_FOUND_*) ───────────────────────────────────────────
    NOT_FOUND = "NOT_FOUND"
    NOT_FOUND_USER = "NOT_FOUND_USER"
    NOT_FOUND_CREATOR = "NOT_FOUND_CREATOR"
    NOT_FOUND_BOOKING = "NOT_FOUND_BOOKING"
    NOT_FOUND_JOB = "NOT_FOUND_JOB"
    NOT_FOUND_QUESTION = "NOT_FOUND_QUESTION"
    NOT_FOUND_MESSAGE = "NOT_FOUND_MESSAGE"
    NOT_FOUND_NOTIFICATION = "NOT_FOUND_NOTIFICATION"
    NOT_FOUND_SESSION = "NOT_FOUND_SESSION"

    # ── Conflict (CONFLICT_*) ────────────────────────────────────────────
    CONFLICT_SLOT_UNAVAILABLE = "CONFLICT_SLOT_UNAVAILABLE"
    CONFLICT_DUPLICATE_REQUEST = "CONFLICT_DUPLICATE_REQUEST"

    # ── Rate Limiting (RATE_LIMIT_*) ───────────────────────────────────────
    TOO_MANY_REQUESTS = "TOO_MANY_REQUESTS"

    # ── Internal (INTERNAL_*) ─────────────────────────────────────────────
    INTERNAL_ERROR = "INTERNAL_ERROR"
    INTERNAL_SERVICE_ERROR = "INTERNAL_SERVICE_ERROR"


# ── Default mapping: status code → fallback error code ────────────────────

_STATUS_TO_ERROR_CODE: dict[int, str] = {
    400: ErrorCode.VALIDATION_ERROR,
    401: ErrorCode.AUTH_INVALID_CREDENTIALS,
    403: ErrorCode.PERMISSION_DENIED,
    404: ErrorCode.NOT_FOUND,
    409: ErrorCode.CONFLICT_SLOT_UNAVAILABLE,
    422: ErrorCode.VALIDATION_INVALID_INPUT,
    429: ErrorCode.TOO_MANY_REQUESTS,
    500: ErrorCode.INTERNAL_ERROR,
    503: ErrorCode.SERVICE_UNAVAILABLE,
}


def error_code_for_status(status_code: int) -> str:
    """Return the default *error_code* for an HTTP *status_code*."""
    return _STATUS_TO_ERROR_CODE.get(status_code, ErrorCode.INTERNAL_ERROR)


# ── Custom Exception ──────────────────────────────────────────────────────


class APIHttpError(HttpError):
    """An HTTP error that carries a structured *error_code* and optional *details*.

    Usage::

        raise APIHttpError(403, "Only clients can book appointments.",
                           error_code=ErrorCode.PERMISSION_CLIENT_ONLY)

    If *error_code* is omitted it is derived from the *status_code* via
    :func:`error_code_for_status`.
    """

    def __init__(
        self,
        status_code: int,
        message: str,
        error_code: str | None = None,
        details: dict[str, Any] | None = None,
    ):
        super().__init__(status_code, message)
        self.error_code = error_code or error_code_for_status(status_code)
        self.details = details or {}


# ── Request ID utility ────────────────────────────────────────────────────


def get_request_id(request) -> str:
    """Return the *request_id* attached to *request* (or a placeholder)."""
    return getattr(request, "request_id", "00000000-0000-0000-0000-000000000000")


def build_error_payload(
    request,
    status_code: int,
    error_code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the standard error envelope dict returned to clients.

    All exception handlers should use this helper so that every error
    response has the same shape.
    """
    return {
        "request_id": get_request_id(request),
        "error_code": error_code,
        "message": message,
        "details": details or {},
    }
