import logging
from datetime import datetime, timedelta

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot

logger = logging.getLogger(__name__)


@login_required
def creator_ical_feed(request):
    """Generate and return an iCal feed for the requesting creator."""
    user = request.user
    if not user.is_creator:
        return redirect("dashboard")

    try:
        from icalendar import Calendar
        from icalendar import Event as ICalEvent
    except ImportError:
        logger.error("icalendar package is not installed. Run: pip install icalendar>=5.0")
        return HttpResponse(
            "iCal export unavailable. Please contact support.",
            status=503,
            content_type="text/plain",
        )

    cal = Calendar()
    cal.add("prodid", "-//Ujuzi.Space//Creator Calendar//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")
    cal.add("x-wr-calname", f"Ujuzi.Space - {user.get_full_name() or user.username}")
    cal.add("x-wr-timezone", "Africa/Nairobi")

    now = timezone.now()

    try:
        profile = user.creator_profile
        slots = AvailabilitySlot.objects.filter(
            creator=profile,
            date__gte=now.date(),
        ).order_by("date", "start_time")
        for slot in slots:
            event = ICalEvent()
            event.add("uid", f"slot-{slot.id}@wakilplus.co.ke")
            event.add("summary", "Available for Booking" if not slot.is_booked else "Booked Slot")
            event.add("dtstart", datetime.combine(slot.date, slot.start_time))
            event.add("dtend", datetime.combine(slot.date, slot.end_time))
            event.add("status", "TENTATIVE" if not slot.is_booked else "CONFIRMED")
            event.add("description", "Ujuzi.Space availability slot")
            cal.add_component(event)
    except Exception as exc:
        logger.warning("[iCal] Could not fetch availability slots: %s", exc)

    try:
        appointments = Appointment.objects.filter(
            creator=profile,
            status=Appointment.Status.CONFIRMED,
            date__gte=now.date(),
        ).select_related("client")
        for appointment in appointments:
            start_dt = datetime.combine(appointment.date, appointment.time)
            event = ICalEvent()
            event.add("uid", f"appt-{appointment.id}@wakilplus.co.ke")
            event.add("summary", f"Consultation with {appointment.client.get_full_name() or appointment.client.username}")
            event.add("dtstart", start_dt)
            event.add("dtend", start_dt + timedelta(hours=1))
            event.add("status", "CONFIRMED")
            if appointment.meeting_link:
                event.add("url", appointment.meeting_link)
                event.add("description", f"Join meeting: {appointment.meeting_link}")
            event.add("location", "Video Call (Ujuzi.Space)")
            cal.add_component(event)
    except Exception as exc:
        logger.warning("[iCal] Could not fetch appointments: %s", exc)

    safe_name = (user.get_full_name() or user.username).replace(" ", "_")
    response = HttpResponse(cal.to_ical(), content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="wakilplus_{safe_name}.ics"'
    return response
