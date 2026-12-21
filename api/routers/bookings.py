from datetime import date

from django.shortcuts import get_object_or_404
from ninja import Router
from ninja.pagination import LimitOffsetPagination, paginate

from api.audit import BOOKING_AVAILABILITY_CHECKED, BOOKING_CREATED, BOOKING_LISTED, audit
from api.auth import JWTAuth
from api.errors import APIHttpError, ErrorCode
from api.idempotency import idempotent_api_action
from api.ratelimit import api_rate_limit
from api.schemas import BookingInput, BookingOutput, BookingSlotOutput
from bookings.models import Appointment
from bookings.services import (
    BookingError,
    available_slots_for_date,
    create_appointment_from_slot,
    expire_stale_booking_holds,
    get_or_create_default_event_type,
)
from profiles.models import CreatorProfile
from users.models import User

router = Router(auth=JWTAuth())


def _booking_payload(appt):
    return {
        "id": appt.id,
        "client_name": appt.client.get_full_name() or appt.client.username,
        "creator_name": appt.creator.user.get_full_name() or appt.creator.user.username,
        "date": appt.date,
        "time": appt.time,
        "status": appt.status,
        "description": appt.message or "",
        "created_at": appt.created_at,
    }


def _resolve_slot_key(*, event_type, payload):
    if payload.slot_key:
        slot_key = payload.slot_key
        return f"legacy:{slot_key}" if slot_key.isdigit() else slot_key

    if not payload.date or not payload.time_slot:
        raise APIHttpError(422, "Provide slot_key, or provide both date and time_slot.", error_code=ErrorCode.VALIDATION_MISSING_FIELD)

    slots = available_slots_for_date(event_type, payload.date)
    selected_time = payload.time_slot.replace(second=0, microsecond=0)
    for slot in slots:
        start = slot.get("start", "")
        if "T" not in start:
            continue
        slot_time = start.split("T", 1)[1][:5]
        if slot_time == selected_time.strftime("%H:%M"):
            return slot["slot_key"]

    raise APIHttpError(409, "That time is not available. Please choose an available slot.", error_code=ErrorCode.VALIDATION_UNAVAILABLE_SLOT)


@router.get("/", response=list[BookingOutput])
@paginate(LimitOffsetPagination)
def list_bookings(request):
    """Retrieve all appointments booked by the authenticated client or creator."""
    user = request.auth
    if user.role == user.Role.CLIENT:
        queryset = Appointment.objects.filter(client=user)
    else:
        # Creator
        profile = getattr(user, "creator_profile", None)
        if not profile:
            return Appointment.objects.none()
        queryset = Appointment.objects.filter(creator=profile)

    queryset = queryset.select_related("client", "creator__user").order_by("-date", "-time", "-id")
    audit(request, BOOKING_LISTED, "Appointment", "bulk", details={"count": queryset.count()})
    return queryset


@router.get("/availability/{creator_id}/", response=list[BookingSlotOutput])
@paginate(LimitOffsetPagination)
def list_availability(request, creator_id: int, day: date):
    """Return service-owned available slots for a creator on a date."""
    creator = get_object_or_404(CreatorProfile, id=creator_id)
    event_type = get_or_create_default_event_type(creator)
    expire_stale_booking_holds()
    slots = available_slots_for_date(event_type, day)
    audit(request, BOOKING_AVAILABILITY_CHECKED, "Appointment", creator_id,
          details={"date": day.isoformat(), "slots_count": len(slots)})
    return slots


@router.post("/", response=BookingOutput)
@idempotent_api_action("api:create-booking")
@api_rate_limit(key="user", rate="10/m")
def create_booking(request, payload: BookingInput):
    """Book a new appointment through the same service layer used by web booking."""
    user = request.auth
    if user.role != User.Role.CLIENT:
        raise APIHttpError(403, "Only clients can book appointments.", error_code=ErrorCode.PERMISSION_CLIENT_ONLY)

    creator = get_object_or_404(CreatorProfile, id=payload.creator_id)
    event_type = (
        get_object_or_404(creator.booking_event_types, id=payload.event_type_id)
        if payload.event_type_id
        else get_or_create_default_event_type(creator)
    )
    expire_stale_booking_holds()
    slot_key = _resolve_slot_key(event_type=event_type, payload=payload)

    try:
        appt = create_appointment_from_slot(
            client=user,
            creator=creator,
            slot_key=slot_key,
            message=payload.description,
            event_type=event_type,
        )
    except BookingError as exc:
        raise APIHttpError(409, str(exc), error_code=ErrorCode.CONFLICT_SLOT_UNAVAILABLE) from exc

    audit(request, BOOKING_CREATED, "Appointment", appt.id,
          details={"creator_id": creator.id, "date": str(appt.date), "time": str(appt.time)})
    return _booking_payload(appt)
