import json
import logging
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from bookings.selectors import (
    calendar_appointments_for_user,
    future_availability_slots,
    get_availability_slot_or_404,
    get_creator_profile_or_404,
)
from bookings.services import availability_calendar_events as _availability_calendar_events
from bookings.services import availability_day_summary_events as _availability_day_summary_events
from bookings.services import (
    available_slots_for_date,
    get_or_create_default_event_type,
)
from bookings.services import create_availability_slots as _create_availability_slots
from profiles.models import CreatorProfile
from users.models import User

logger = logging.getLogger(__name__)


@login_required
def calendar_view(request):
    """Calendar view for appointments."""
    user = request.user
    appointments = calendar_appointments_for_user(user)
    events = []

    for appointment in appointments:
        events.append(
            {
                "id": appointment.id,
                "title": (
                    f"{'Phone ' if appointment.status == 'CONFIRMED' else 'Pending '}"
                    f"{appointment.creator.user.get_full_name() if user.role == User.Role.CLIENT else appointment.client.get_full_name()}"
                ),
                "start": f"{appointment.date}T{appointment.time}",
                "url": f"/appointments/{appointment.id}/join/" if appointment.meeting_link else None,
                "backgroundColor": (
                    "#10b981"
                    if appointment.status == Appointment.Status.CONFIRMED
                    else "#f59e0b"
                    if appointment.status == Appointment.Status.PENDING
                    else "#ef4444"
                    if appointment.status == Appointment.Status.CANCELLED
                    else "#6b7280"
                ),
            }
        )

    return render(request, "appointments/calendar.html", {"events": events})


@login_required
def manage_availability_view(request):
    """View and manage availability slots for creators."""
    if not request.user.is_creator:
        return redirect("home")

    try:
        profile = request.user.creator_profile
    except CreatorProfile.DoesNotExist:
        messages.error(request, "Please complete your profile first.")
        return redirect("creator_profile_setup")

    if request.method == "POST" and request.POST.get("action") == "clear_availability_day":
        try:
            date_obj = datetime.strptime(request.POST.get("date", ""), "%Y-%m-%d").date()
            if date_obj < timezone.localdate():
                messages.error(request, "Past availability cannot be changed.")
            else:
                deleted_count, _ = AvailabilitySlot.objects.filter(
                    creator=profile,
                    date=date_obj,
                    is_booked=False,
                ).delete()
                if deleted_count:
                    messages.success(request, f"{date_obj} is now unavailable for new bookings.")
                else:
                    messages.info(request, "No open slots were available to remove for that day.")
        except ValueError:
            messages.error(request, "Please choose a valid availability date.")
        return redirect("manage_availability")

    if request.method == "POST":
        try:
            date_obj, created_count = _create_availability_slots(
                profile,
                request.POST.get("date"),
                request.POST.get("start_time"),
                request.POST.get("end_time"),
            )
            messages.success(request, f"{created_count} availability slots created for {date_obj}.")
        except ValueError as exc:
            messages.error(request, str(exc))
        except Exception:
            logger.exception("Unable to create availability")
            messages.error(request, "Availability could not be saved. Please try again.")
        return redirect("manage_availability")

    future_slots = future_availability_slots(profile)
    availability_slots = [
        {
            "id": slot.id,
            "date": slot.date.isoformat(),
            "start": slot.start_time.strftime("%H:%M"),
            "end": slot.end_time.strftime("%H:%M"),
            "label": f"{slot.start_time.strftime('%H:%M')} - {slot.end_time.strftime('%H:%M')}",
            "is_booked": slot.is_booked,
        }
        for slot in future_slots.order_by("date", "start_time")
    ]

    return render(
        request,
        "creator/manage_availability.html",
        {
            "summary_events": json.dumps(_availability_day_summary_events(profile)),
            "detail_events": json.dumps(_availability_calendar_events(profile)),
            "availability_slots_json": json.dumps(availability_slots),
            "profile": profile,
            "open_slot_count": future_slots.filter(is_booked=False).count(),
            "booked_slot_count": future_slots.filter(is_booked=True).count(),
            "available_day_count": future_slots.filter(is_booked=False).values("date").distinct().count(),
        },
    )


def api_available_slots(request):
    """JSON endpoint to fetch available slots for a creator on a specific date."""
    creator_id = request.GET.get("creator_id")
    date_str = request.GET.get("date")
    exclude_appointment_id = request.GET.get("exclude_appointment")

    if not creator_id or not date_str:
        return JsonResponse({"error": "Missing parameters"}, status=400)

    try:
        date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
        creator = get_creator_profile_or_404(creator_id)
        event_type = get_or_create_default_event_type(creator)
        exclude_id = None
        if exclude_appointment_id and str(exclude_appointment_id).isdigit():
            exclude_id = int(exclude_appointment_id)
        data = available_slots_for_date(
            event_type,
            date_obj,
            exclude_appointment_id=exclude_id,
        )
        return JsonResponse({"slots": data})
    except Exception as exc:
        return JsonResponse({"error": str(exc)}, status=400)



@login_required
def delete_availability_slot_view(request, slot_id):
    """AJAX view to delete an unbooked availability slot owned by the creator."""
    if request.method != "POST":
        return JsonResponse({"error": "Method not allowed"}, status=405)

    try:
        slot = get_availability_slot_or_404(slot_id)
        if slot.creator.user != request.user:
            return JsonResponse({"error": "Unauthorized"}, status=403)
        if slot.is_booked:
            return JsonResponse({"error": "Cannot delete a booked slot"}, status=400)

        slot.delete()
        return JsonResponse({"status": "success"})
    except Exception as exc:
        logger.error("Error deleting slot: %s", exc)
        return JsonResponse({"error": str(exc)}, status=500)
