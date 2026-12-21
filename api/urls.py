from django.http import Http404, HttpRequest, JsonResponse
from django.urls import path
from django_ratelimit.exceptions import Ratelimited
from ninja import NinjaAPI
from ninja.errors import HttpError as NinjaHttpError
from ninja.errors import ValidationError

from api.errors import (
    APIHttpError,
    ErrorCode,
    build_error_payload,
    error_code_for_status,
)
from api.openapi_extras import OPENAPI_EXTRA
from api.routers.ai import router as ai_router
from api.routers.audit import router as audit_router
from api.routers.auth import router as auth_router
from api.routers.bookings import router as bookings_router
from api.routers.community import router as community_router
from api.routers.jobs import router as jobs_router
from api.routers.creators import router as creators_router
from api.routers.messages import router as messages_router
from api.routers.notifications import router as notifications_router

# ── Exception Handlers ────────────────────────────────────────────────────


def _api_http_error_handler(request: HttpRequest, exc: APIHttpError) -> JsonResponse:
    """Handle ``APIHttpError`` — the primary custom error class."""
    payload = build_error_payload(
        request,
        status_code=exc.status_code,
        error_code=exc.error_code,
        message=str(exc),
        details=exc.details,
    )
    return JsonResponse(payload, status=exc.status_code)


def _ninja_http_error_handler(request: HttpRequest, exc: NinjaHttpError) -> JsonResponse:
    """Handle vanilla Ninja ``HttpError`` (raised by code not yet migrated)."""
    error_code = getattr(exc, "error_code", None) or error_code_for_status(exc.status_code)
    details = getattr(exc, "details", {})
    payload = build_error_payload(
        request,
        status_code=exc.status_code,
        error_code=error_code,
        message=str(exc),
        details=details,
    )
    return JsonResponse(payload, status=exc.status_code)


def _validation_error_handler(request: HttpRequest, exc: ValidationError) -> JsonResponse:
    """Handle ``ValidationError`` — wraps field-level errors in ``details``."""
    payload = build_error_payload(
        request,
        status_code=422,
        error_code=ErrorCode.VALIDATION_ERROR,
        message="Request validation failed",
        details={"errors": exc.errors if hasattr(exc, "errors") else str(exc)},
    )
    return JsonResponse(payload, status=422)


def _ratelimited_handler(request: HttpRequest, exc: Ratelimited) -> JsonResponse:
    """Handle ``Ratelimited`` — raised by bare ``@ratelimit`` decorators."""
    payload = build_error_payload(
        request,
        status_code=429,
        error_code=ErrorCode.TOO_MANY_REQUESTS,
        message="Too many requests. Please try again later.",
    )
    return JsonResponse(payload, status=429)


def _http404_handler(request: HttpRequest, exc: Http404) -> JsonResponse:
    """Handle Django ``Http404`` — returns a structured 404."""
    payload = build_error_payload(
        request,
        status_code=404,
        error_code=ErrorCode.NOT_FOUND,
        message=str(exc) or "Resource not found",
    )
    return JsonResponse(payload, status=404)


def _generic_handler(request: HttpRequest, exc: Exception) -> JsonResponse:
    """Last-resort handler for any unhandled exception (keeps envelope shape)."""
    payload = build_error_payload(
        request,
        status_code=500,
        error_code=ErrorCode.INTERNAL_ERROR,
        message="An unexpected error occurred",
    )
    return JsonResponse(payload, status=500)


# ── API Instance ──────────────────────────────────────────────────────────

api = NinjaAPI(
    title="Ujuzi.Space REST API",
    version="1.0.0",
    description=(
        "Official REST API for the Ujuzi.Space creative talent marketplace. "
        "Powers the mobile app and partner integrations. "
        "All endpoints require a JWT `Bearer` token unless marked otherwise — "
        "obtain one via `POST /auth/login`."
    ),
    urls_namespace="api-v1",
    openapi_extra=OPENAPI_EXTRA,
)

# Register exception handlers in order of specificity (most specific first).
api.add_exception_handler(APIHttpError, _api_http_error_handler)  # type: ignore[arg-type]
api.add_exception_handler(NinjaHttpError, _ninja_http_error_handler)  # type: ignore[arg-type]
api.add_exception_handler(Ratelimited, _ratelimited_handler)
api.add_exception_handler(Http404, _http404_handler)  # type: ignore[arg-type]
api.add_exception_handler(ValidationError, _validation_error_handler)  # type: ignore[arg-type]
api.add_exception_handler(Exception, _generic_handler)  # type: ignore[arg-type]


api.add_router("/auth", auth_router, tags=["Authentication"])
api.add_router("/creators", creators_router, tags=["Creators"])
api.add_router("/bookings", bookings_router, tags=["Bookings"])
api.add_router("/jobs", jobs_router, tags=["Jobs"])
api.add_router("/messages", messages_router, tags=["Messages"])
api.add_router("/community", community_router, tags=["Community"])
api.add_router("/ai", ai_router, tags=["AI Assistant"])
api.add_router("/notifications", notifications_router, tags=["Notifications"])
api.add_router("/audit", audit_router, tags=["Audit"])

urlpatterns = [
    path("", api.urls),
]
