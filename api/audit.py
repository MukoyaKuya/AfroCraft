"""
Audit logging helpers for Django Ninja routers.

Provides concise wrappers around :class:`security.audit_service.AuditService`
so that API endpoints can log events in one line without repeating the
``request`` extraction logic.

Usage in a Ninja router::

    from api.audit import audit

    @router.post(...)
    def create_booking(request, payload):
        ...
        audit(request, "booking_created", "Appointment", appt.id,
              details={"creator_id": creator.id})
        return result
"""

from contextlib import suppress

from security.audit_service import AuditService

# ── Shared action constants ───────────────────────────────────────────────


# Bookings
BOOKING_CREATED = "booking_created"
BOOKING_LISTED = "booking_listed"
BOOKING_AVAILABILITY_CHECKED = "booking_availability_checked"

# Jobs
JOB_CREATED = "job_created"
JOB_LISTED = "job_listed"

# Messages
MESSAGE_SENT = "message_sent"
MESSAGE_LISTED = "message_listed"

# AI Assistant
AI_CHAT_SENT = "ai_chat_sent"
AI_SESSION_CREATED = "ai_session_created"

# Community / Q&A
QUESTION_VIEWED = "question_viewed"
QUESTION_LISTED = "question_listed"

# Notifications
NOTIFICATION_READ = "notification_marked_read"
NOTIFICATION_LISTED = "notification_listed"

# Audit trail
AUDIT_TRAIL_VIEWED = "audit_trail_viewed"


# ── Helper ────────────────────────────────────────────────────────────────


def audit(
    request,
    event_type: str,
    resource_type: str,
    resource_id: str | int,
    *,
    details: dict | None = None,
    severity: str = "low",
) -> None:
    """Log a resource audit event for a Ninja API endpoint.

    Parameters
    ----------
    request
        The Ninja request object (must have ``request.auth``).
    event_type
        Short snake_case label for the event (e.g. ``"booking_created"``).
        Stored in ``details.event_type``.
    resource_type
        Domain type of the resource (e.g. ``"Appointment"``, ``"Job"``).
    resource_id
        Primary-key or UUID of the resource being acted upon.
    details
        Optional additional structured data to store with the event.
    severity
        One of ``"low"``, ``"medium"``, ``"high"``, ``"critical"``.
    """
    with suppress(Exception):
        AuditService.log_resource_event(
            request=request,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=str(resource_id),
            details=details,
            severity=severity,
        )
