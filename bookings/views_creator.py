import json
import logging
from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import redirect, render
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot
from bookings.selectors import get_creator_appointment_or_404
from bookings.services import availability_day_summary_events as _availability_day_summary_events
from bookings.services import create_availability_slots as _create_availability_slots
from community.notifications import create_notification
from profiles.models import CreatorProfile

logger = logging.getLogger(__name__)


@login_required
def mark_appointment_complete_view(request, appointment_id):
    """Creator marks a confirmed appointment as complete."""
    if request.method != "POST":
        return redirect("creator_appointments")

    if not request.user.is_creator:
        messages.error(request, "Permission denied.")
        return redirect("creator_appointments")

    appointment = get_creator_appointment_or_404(appointment_id, request.user)

    if appointment.status == Appointment.Status.CONFIRMED:
        appointment.status = Appointment.Status.COMPLETED
        appointment.save()

        creator_name = appointment.creator.user.get_full_name() or appointment.creator.user.username
        create_notification(
            recipient=appointment.client,
            title="Appointment Completed",
            message=f"{creator_name} marked your appointment as complete. You can now leave a review.",
            link=f"/appointments/{appointment.id}/detail/",
        )
        messages.success(request, "Appointment marked as complete.")

    return redirect("creator_appointments")


@login_required
def creator_appointments_view(request):
    """List creator appointments and manage quick availability actions."""
    if not request.user.is_creator:
        return redirect("home")

    try:
        creator_profile = request.user.creator_profile
    except CreatorProfile.DoesNotExist:
        messages.warning(request, "Please complete your profile setup first.")
        return redirect("creator_profile_setup")

    if request.method == "POST" and request.POST.get("action") == "clear_availability_day":
        try:
            date_obj = datetime.strptime(request.POST.get("date", ""), "%Y-%m-%d").date()
            if date_obj < timezone.localdate():
                messages.error(request, "Past availability cannot be changed.")
            else:
                deleted_count, _ = AvailabilitySlot.objects.filter(
                    creator=creator_profile,
                    date=date_obj,
                    is_booked=False,
                ).delete()
                if deleted_count:
                    messages.success(
                        request,
                        f"{deleted_count} open slot(s) marked unavailable for {date_obj:%B %d, %Y}.",
                    )
                else:
                    messages.info(request, "No open slots were available to remove for that day.")
        except ValueError:
            messages.error(request, "Choose a valid date.")
        return redirect("creator_appointments")

    if request.method == "POST" and request.POST.get("action") == "add_availability":
        try:
            date_obj, created_count = _create_availability_slots(
                creator_profile,
                request.POST.get("date"),
                request.POST.get("start_time"),
                request.POST.get("end_time"),
            )
            if created_count:
                messages.success(request, f"{created_count} booking slots opened for {date_obj:%B %d, %Y}.")
            else:
                messages.info(request, "Those booking slots already exist.")
        except ValueError as exc:
            messages.error(request, str(exc))
        except Exception:
            logger.exception("Unable to create creator availability")
            messages.error(request, "Availability could not be saved. Please try again.")
        return redirect("creator_appointments")

    status_filter = request.GET.get("status")
    appointments = creator_profile.creator_appointments.select_related("client").order_by("-date", "-time")
    if status_filter:
        appointments = appointments.filter(status=status_filter)

    appointment_counts = creator_profile.creator_appointments.aggregate(
        total=Count("id"),
        confirmed=Count("id", filter=Q(status=Appointment.Status.CONFIRMED)),
        pending=Count("id", filter=Q(status=Appointment.Status.PENDING)),
    )
    now_local = timezone.localtime()
    future_slots = list(
        creator_profile.availability_slots.filter(date__gte=now_local.date())
        # Today's open slots whose time already passed are no longer bookable.
        .exclude(date=now_local.date(), end_time__lte=now_local.time(), is_booked=False)
        .order_by("date", "start_time")
    )
    availability_slots = [
        {
            "id": slot.id,
            "date": slot.date.isoformat(),
            "start": slot.start_time.strftime("%H:%M"),
            "end": slot.end_time.strftime("%H:%M"),
            "label": f"{slot.start_time.strftime('%I:%M %p')} - {slot.end_time.strftime('%I:%M %p')}",
            "is_booked": slot.is_booked,
        }
        for slot in future_slots
    ]
    open_slot_count = sum(1 for slot in future_slots if not slot.is_booked)
    booked_slot_count = sum(1 for slot in future_slots if slot.is_booked)

    return render(
        request,
        "appointments/creator_list.html",
        {
            "appointments": appointments,
            "filter": status_filter,
            "availability_events": json.dumps(_availability_day_summary_events(creator_profile)),
            "availability_slots_json": json.dumps(availability_slots),
            "open_slot_count": open_slot_count,
            "booked_slot_count": booked_slot_count,
            "appointment_count": appointment_counts["total"],
            "confirmed_count": appointment_counts["confirmed"],
            "pending_count": appointment_counts["pending"],
        },
    )
