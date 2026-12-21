from datetime import datetime, time, timedelta

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.text import slugify

from bookings.models import Appointment, AvailabilityOverride, AvailabilitySlot, BookingEventType, BookingHold

ACTIVE_APPOINTMENT_STATUSES = [
    Appointment.Status.PENDING,
    Appointment.Status.CONFIRMED,
]


def get_or_create_default_event_type(profile):
    event_type, _ = BookingEventType.objects.get_or_create(
        creator=profile,
        slug="discovery-call",
        defaults={
            "name": "Discovery Call",
            "description": "A private call with this creator to discuss your project.",
            "duration_minutes": 30,
            "location_label": "Video Meeting (Jitsi)",
        },
    )
    return event_type


def get_or_create_service_event_type(profile, service_slug):
    """
    Get or create a BookingEventType for a specific service offering by a creator.
    Falls back to default event type if service_slug is missing or invalid.
    """
    if not service_slug:
        return get_or_create_default_event_type(profile)

    from services.models import Service

    offering = profile.posted_services.filter(service__slug=service_slug, is_active=True).select_related("service").first()
    service_obj = offering.service if offering else Service.objects.filter(slug=service_slug, is_active=True).first()

    if not service_obj:
        return get_or_create_default_event_type(profile)

    price = offering.price if offering else profile.hourly_rate
    description = (offering.custom_description if offering and offering.custom_description else service_obj.description) or f"{service_obj.name} service with this creator."

    event_type, created = BookingEventType.objects.get_or_create(
        creator=profile,
        slug=service_slug[:140],
        defaults={
            "name": service_obj.name[:120],
            "description": description,
            "duration_minutes": 60,
            "price": price,
            "location_label": "Online / Service Delivery",
        },
    )

    if not created:
        update_fields = []
        if event_type.price != price:
            event_type.price = price
            update_fields.append("price")
        if event_type.name != service_obj.name[:120]:
            event_type.name = service_obj.name[:120]
            update_fields.append("name")
        if update_fields:
            event_type.save(update_fields=update_fields)

    return event_type


def create_event_type(profile, name, **kwargs):
    slug = kwargs.pop("slug", "") or slugify(name) or "consultation"
    return BookingEventType.objects.create(
        creator=profile,
        slug=slug,
        name=name,
        **kwargs,
    )


def create_availability_slots(profile, date_str, start_time_str, end_time_str):
    """Validate and create 30-minute availability slots for a creator."""
    if not date_str or not start_time_str or not end_time_str:
        raise ValueError("Choose a date, start time, and end time.")

    date_obj = datetime.strptime(date_str, "%Y-%m-%d").date()
    start_time = datetime.strptime(start_time_str, "%H:%M").time()
    end_time = datetime.strptime(end_time_str, "%H:%M").time()

    if date_obj < timezone.localdate():
        raise ValueError("Availability cannot be added for a past date.")

    current_dt = datetime.combine(date_obj, start_time)
    limit_dt = datetime.combine(date_obj, end_time)
    if limit_dt <= current_dt:
        raise ValueError("End time must be later than start time.")
    if (limit_dt - current_dt) < timedelta(minutes=30):
        raise ValueError("Availability must include at least one 30-minute slot.")

    created_count = 0
    with transaction.atomic():
        while current_dt + timedelta(minutes=30) <= limit_dt:
            slot_end = current_dt + timedelta(minutes=30)
            _, created = AvailabilitySlot.objects.get_or_create(
                creator=profile,
                date=date_obj,
                start_time=current_dt.time(),
                defaults={"end_time": slot_end.time()},
            )
            created_count += int(created)
            current_dt = slot_end

    return date_obj, created_count


def availability_calendar_events(profile):
    """Return FullCalendar events for a creator's future availability."""
    slots = AvailabilitySlot.objects.filter(
        creator=profile,
        date__gte=timezone.localdate(),
    ).order_by("date", "start_time")
    return [
        {
            "id": slot.id,
            "title": "Booked" if slot.is_booked else slot.start_time.strftime("%I:%M %p"),
            "start": f"{slot.date}T{slot.start_time}",
            "end": f"{slot.date}T{slot.end_time}",
            "backgroundColor": "#f97316" if slot.is_booked else "#0A66C2",
            "borderColor": "#ea580c" if slot.is_booked else "#084f96",
            "extendedProps": {"isBooked": slot.is_booked},
        }
        for slot in slots
    ]


def availability_day_summary_events(profile):
    """Return one compact month-calendar summary event per availability date."""
    now_local = timezone.localtime()
    slots = (
        AvailabilitySlot.objects.filter(
            creator=profile,
            date__gte=now_local.date(),
        )
        # Today's open slots whose time already passed are no longer bookable.
        .exclude(date=now_local.date(), end_time__lte=now_local.time(), is_booked=False)
        .values("date")
        .annotate(
            total=Count("id"),
            booked=Count("id", filter=Q(is_booked=True)),
        )
        .order_by("date")
    )

    events = []
    for day in slots:
        open_count = day["total"] - day["booked"]
        if open_count and day["booked"]:
            title = f"{open_count} open - {day['booked']} booked"
            color = "#0A66C2"
        elif open_count:
            title = f"{open_count} open"
            color = "#0A66C2"
        else:
            title = f"{day['booked']} booked"
            color = "#f97316"
        events.append(
            {
                "title": title,
                "start": str(day["date"]),
                "allDay": True,
                "backgroundColor": color,
                "borderColor": color,
            }
        )
    return events


def _local_datetime(date_obj, time_obj):
    dt = datetime.combine(date_obj, time_obj)
    if timezone.is_naive(dt):
        return timezone.make_aware(dt, timezone.get_current_timezone())
    return dt


def _daterange(start_date, end_date):
    current = start_date
    while current <= end_date:
        yield current
        current += timedelta(days=1)


def _day_intervals(event_type, date_obj):
    overrides = list(
        AvailabilityOverride.objects.filter(event_type=event_type, date=date_obj).order_by("start_time")
    )
    if overrides and any(not override.is_available for override in overrides):
        return []

    available_overrides = [
        override
        for override in overrides
        if override.is_available and override.start_time and override.end_time
    ]
    if available_overrides:
        return [(override.start_time, override.end_time) for override in available_overrides]

    rules = event_type.availability_rules.filter(
        weekday=date_obj.weekday(),
        is_active=True,
    ).order_by("start_time")
    return [(rule.start_time, rule.end_time) for rule in rules]


def _overlaps(start_a, end_a, start_b, end_b):
    return start_a < end_b and end_a > start_b


def _blocked_intervals(event_type, date_obj, exclude_appointment_id=None):
    duration = timedelta(minutes=event_type.duration_minutes)
    buffer_before = timedelta(minutes=event_type.buffer_before_minutes)
    buffer_after = timedelta(minutes=event_type.buffer_after_minutes)
    day_start = _local_datetime(date_obj, time.min)
    day_end = _local_datetime(date_obj, time.max)

    intervals = []
    appointments = Appointment.objects.filter(
        creator=event_type.creator,
        date=date_obj,
        status__in=ACTIVE_APPOINTMENT_STATUSES,
    )
    if exclude_appointment_id:
        appointments = appointments.exclude(pk=exclude_appointment_id)
    for appointment in appointments:
        start_at = _local_datetime(appointment.date, appointment.time) - buffer_before
        end_at = _local_datetime(appointment.date, appointment.time) + duration + buffer_after
        intervals.append((start_at, end_at))

    holds = BookingHold.objects.filter(
        event_type=event_type,
        status=BookingHold.Status.HELD,
        expires_at__gt=timezone.now(),
        start_at__lt=day_end,
        end_at__gt=day_start,
    )
    if exclude_appointment_id:
        holds = holds.exclude(appointment_id=exclude_appointment_id)
    intervals.extend((hold.start_at - buffer_before, hold.end_at + buffer_after) for hold in holds)
    return intervals


def _legacy_slot_payload(slot):
    return {
        "slot_key": f"legacy:{slot.id}",
        "id": slot.id,
        "source": "legacy",
        "date": slot.date.isoformat(),
        "start": f"{slot.date}T{slot.start_time.strftime('%H:%M:%S')}",
        "end": f"{slot.date}T{slot.end_time.strftime('%H:%M:%S')}",
        "title": slot.start_time.strftime("%I:%M %p"),
        "display_time": slot.start_time.strftime("%I:%M %p"),
    }


def available_slots_for_date(event_type, date_obj, include_legacy=True, exclude_appointment_id=None):
    today = timezone.localdate()
    latest_date = today + timedelta(days=event_type.booking_window_days)
    if date_obj < today or date_obj > latest_date or not event_type.is_active:
        return []

    now = timezone.localtime()
    minimum_start = now + timedelta(minutes=event_type.minimum_notice_minutes)
    duration = timedelta(minutes=event_type.duration_minutes)
    intervals = _day_intervals(event_type, date_obj)
    blocked = _blocked_intervals(event_type, date_obj, exclude_appointment_id=exclude_appointment_id)

    appointments_qs = Appointment.objects.filter(
        creator=event_type.creator,
        date=date_obj,
        status__in=ACTIVE_APPOINTMENT_STATUSES,
    )
    if exclude_appointment_id:
        appointments_qs = appointments_qs.exclude(pk=exclude_appointment_id)
    booked_count = appointments_qs.count()
    if booked_count >= event_type.daily_booking_limit:
        return []

    slots_by_start = {}
    for start_time, end_time in intervals:
        current = _local_datetime(date_obj, start_time)
        limit = _local_datetime(date_obj, end_time)
        while current + duration <= limit:
            slot_end = current + duration
            if current >= minimum_start and not any(
                _overlaps(current, slot_end, blocked_start, blocked_end)
                for blocked_start, blocked_end in blocked
            ):
                slot_key = f"generated:{current.isoformat()}"
                slots_by_start[current] = {
                    "slot_key": slot_key,
                    "id": slot_key,
                    "source": "generated",
                    "date": date_obj.isoformat(),
                    "start": current.isoformat(),
                    "end": slot_end.isoformat(),
                    "title": current.strftime("%I:%M %p"),
                    "display_time": current.strftime("%I:%M %p"),
                }
            current += duration

    if include_legacy:
        legacy_slots = AvailabilitySlot.objects.filter(
            creator=event_type.creator,
            date=date_obj,
            is_booked=False,
        ).order_by("start_time")
        for legacy_slot in legacy_slots:
            legacy_start = _local_datetime(legacy_slot.date, legacy_slot.start_time)
            legacy_end = _local_datetime(legacy_slot.date, legacy_slot.end_time)
            if legacy_start >= minimum_start and not any(
                _overlaps(legacy_start, legacy_end, blocked_start, blocked_end)
                for blocked_start, blocked_end in blocked
            ):
                slots_by_start.setdefault(legacy_start, _legacy_slot_payload(legacy_slot))

    return [slots_by_start[key] for key in sorted(slots_by_start)]


def _get_calendar_data_context(event_type, start_date, end_date):
    overrides_qs = AvailabilityOverride.objects.filter(
        event_type=event_type,
        date__range=(start_date, end_date)
    ).order_by("start_time")
    
    rules = list(event_type.availability_rules.filter(is_active=True).order_by("start_time"))
    
    appointments_qs = Appointment.objects.filter(
        creator=event_type.creator,
        date__range=(start_date, end_date),
        status__in=ACTIVE_APPOINTMENT_STATUSES,
    )
    
    day_start_dt = _local_datetime(start_date, time.min)
    day_end_dt = _local_datetime(end_date, time.max)
    holds_qs = BookingHold.objects.filter(
        event_type=event_type,
        status=BookingHold.Status.HELD,
        expires_at__gt=timezone.now(),
        start_at__lt=day_end_dt,
        end_at__gt=day_start_dt,
    )
    
    legacy_slots_qs = AvailabilitySlot.objects.filter(
        creator=event_type.creator,
        date__range=(start_date, end_date),
    )
    
    overrides_by_date = {}
    for o in overrides_qs:
        overrides_by_date.setdefault(o.date, []).append(o)
        
    rules_by_weekday = {}
    for r in rules:
        rules_by_weekday.setdefault(r.weekday, []).append(r)
        
    appointments_by_date = {}
    for apt in appointments_qs:
        appointments_by_date.setdefault(apt.date, []).append(apt)
        
    holds_by_date = {}
    for hold in holds_qs:
        hold_date = timezone.localtime(hold.start_at).date()
        holds_by_date.setdefault(hold_date, []).append(hold)
        
    legacy_slots_by_date = {}
    for slot in legacy_slots_qs:
        legacy_slots_by_date.setdefault(slot.date, []).append(slot)
        
    return {
        "overrides_by_date": overrides_by_date,
        "rules_by_weekday": rules_by_weekday,
        "appointments_by_date": appointments_by_date,
        "holds_by_date": holds_by_date,
        "legacy_slots_by_date": legacy_slots_by_date,
    }


def _available_slots_for_date_bulk(
    event_type, date_obj, minimum_start, duration,
    overrides_by_date, rules_by_weekday, appointments_by_date, holds_by_date, legacy_slots_by_date
):
    today = timezone.localdate()
    latest_date = today + timedelta(days=event_type.booking_window_days)
    if date_obj < today or date_obj > latest_date or not event_type.is_active:
        return []
        
    overrides = overrides_by_date.get(date_obj, [])
    if overrides and any(not override.is_available for override in overrides):
        intervals = []
    elif overrides:
        available_overrides = [
            o for o in overrides if o.is_available and o.start_time and o.end_time
        ]
        intervals = [(o.start_time, o.end_time) for o in available_overrides]
    else:
        rules = rules_by_weekday.get(date_obj.weekday(), [])
        intervals = [(r.start_time, r.end_time) for r in rules]
        
    buffer_before = timedelta(minutes=event_type.buffer_before_minutes)
    buffer_after = timedelta(minutes=event_type.buffer_after_minutes)
    blocked = []
    
    day_appointments = appointments_by_date.get(date_obj, [])
    for appointment in day_appointments:
        start_at = _local_datetime(appointment.date, appointment.time) - buffer_before
        end_at = _local_datetime(appointment.date, appointment.time) + duration + buffer_after
        blocked.append((start_at, end_at))
        
    day_holds = holds_by_date.get(date_obj, [])
    blocked.extend((hold.start_at - buffer_before, hold.end_at + buffer_after) for hold in day_holds)
    
    if len(day_appointments) >= event_type.daily_booking_limit:
        return []
        
    slots_by_start = {}
    for start_time, end_time in intervals:
        current = _local_datetime(date_obj, start_time)
        limit = _local_datetime(date_obj, end_time)
        while current + duration <= limit:
            slot_end = current + duration
            if current >= minimum_start and not any(
                _overlaps(current, slot_end, blocked_start, blocked_end)
                for blocked_start, blocked_end in blocked
            ):
                slot_key = f"generated:{current.isoformat()}"
                slots_by_start[current] = {
                    "slot_key": slot_key,
                    "id": slot_key,
                    "source": "generated",
                    "date": date_obj.isoformat(),
                    "start": current.isoformat(),
                    "end": slot_end.isoformat(),
                    "title": current.strftime("%I:%M %p"),
                    "display_time": current.strftime("%I:%M %p"),
                }
            current += duration
            
    legacy_slots = legacy_slots_by_date.get(date_obj, [])
    for legacy_slot in legacy_slots:
        if legacy_slot.is_booked:
            continue
        legacy_start = _local_datetime(legacy_slot.date, legacy_slot.start_time)
        legacy_end = _local_datetime(legacy_slot.date, legacy_slot.end_time)
        if legacy_start >= minimum_start and not any(
            _overlaps(legacy_start, legacy_end, blocked_start, blocked_end)
            for blocked_start, blocked_end in blocked
        ):
            slots_by_start.setdefault(legacy_start, _legacy_slot_payload(legacy_slot))
            
    return [slots_by_start[key] for key in sorted(slots_by_start)]


def available_slots_for_range(event_type, start_date=None, end_date=None):
    start_date = start_date or timezone.localdate()
    end_date = end_date or start_date + timedelta(days=event_type.booking_window_days)
    
    ctx = _get_calendar_data_context(event_type, start_date, end_date)
    now = timezone.localtime()
    minimum_start = now + timedelta(minutes=event_type.minimum_notice_minutes)
    duration = timedelta(minutes=event_type.duration_minutes)
    
    slots = []
    for date_obj in _daterange(start_date, end_date):
        slots.extend(_available_slots_for_date_bulk(
            event_type, date_obj, minimum_start, duration,
            ctx["overrides_by_date"], ctx["rules_by_weekday"],
            ctx["appointments_by_date"], ctx["holds_by_date"],
            ctx["legacy_slots_by_date"]
        ))
    return slots


def availability_summary_for_range(event_type, start_date=None, end_date=None):
    start_date = start_date or timezone.localdate()
    end_date = end_date or start_date + timedelta(days=event_type.booking_window_days)
    
    ctx = _get_calendar_data_context(event_type, start_date, end_date)
    now = timezone.localtime()
    minimum_start = now + timedelta(minutes=event_type.minimum_notice_minutes)
    duration = timedelta(minutes=event_type.duration_minutes)
    
    summary = []
    for date_obj in _daterange(start_date, end_date):
        open_slots = _available_slots_for_date_bulk(
            event_type, date_obj, minimum_start, duration,
            ctx["overrides_by_date"], ctx["rules_by_weekday"],
            ctx["appointments_by_date"], ctx["holds_by_date"],
            ctx["legacy_slots_by_date"]
        )
        
        legacy_booked_count = sum(1 for slot in ctx["legacy_slots_by_date"].get(date_obj, []) if slot.is_booked)
        booked_count = len(ctx["appointments_by_date"].get(date_obj, []))
        
        status = "available" if open_slots else "booked" if booked_count or legacy_booked_count else "unavailable"
        summary.append(
            {
                "date": date_obj.isoformat(),
                "status": status,
                "open_count": len(open_slots),
                "booked_count": booked_count + legacy_booked_count,
            }
        )
    return summary


def parse_generated_slot_datetime(slot_key):
    if not slot_key.startswith("generated:"):
        raise ValueError("Invalid generated slot key.")
    start_at = datetime.fromisoformat(slot_key.split(":", 1)[1])
    if timezone.is_naive(start_at):
        start_at = timezone.make_aware(start_at, timezone.get_current_timezone())
    return start_at


def expire_stale_booking_holds():
    return BookingHold.objects.filter(
        status=BookingHold.Status.HELD,
        expires_at__lte=timezone.now(),
    ).update(status=BookingHold.Status.EXPIRED)
