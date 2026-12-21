import logging
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from bookings.models import Appointment, AvailabilitySlot, BookingHold
from bookings.services.availability import (
    available_slots_for_date,
    parse_generated_slot_datetime,
)
from community.emails import EmailService  # noqa: F401 - compatibility for existing patch paths
from payments.models import Payment

logger = logging.getLogger(__name__)

class BookingError(Exception):
    """Custom exception for booking failures."""
    pass


def create_appointment_from_slot(client, creator, slot_key, message, event_type):
    """
    Business service to create an appointment and hold for a specific slot.
    Supports both manual (legacy) slots and dynamic slots.
    """
    if slot_key.startswith("legacy:"):
        with transaction.atomic():
            slot_id = slot_key.split(":", 1)[1]
            try:
                slot = AvailabilitySlot.objects.select_for_update().get(
                    id=slot_id,
                    creator=creator,
                )
            except AvailabilitySlot.DoesNotExist:
                raise BookingError("That time slot is no longer available.") from None

            if slot.is_booked:
                raise BookingError("This time has already been booked. Please choose another one.")

            existing = Appointment.objects.filter(
                client=client,
                creator=creator,
                date=slot.date,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]
            ).exists()
            if existing:
                raise BookingError("You already have an active booking with this creator on this date. Please choose a different date.")

            appointment = Appointment.objects.create(
                client=client,
                creator=creator,
                date=slot.date,
                time=slot.start_time,
                message=message,
                status=Appointment.Status.PENDING,
                slot=slot
            )
            slot.is_booked = True
            slot.save(update_fields=['is_booked'])
            
            BookingHold.objects.create(
                event_type=event_type,
                client=client,
                appointment=appointment,
                start_at=timezone.make_aware(datetime.combine(slot.date, slot.start_time)),
                end_at=timezone.make_aware(datetime.combine(slot.date, slot.end_time)),
                status=BookingHold.Status.BOOKED,
                expires_at=timezone.now() + timedelta(minutes=15),
            )
            return appointment

    # Dynamic slot path
    try:
        start_at = parse_generated_slot_datetime(slot_key)
    except (ValueError, TypeError):
        raise BookingError("Please select a valid time.") from None

    date_obj = timezone.localtime(start_at).date()
    matching_slots = available_slots_for_date(event_type, date_obj)
    selected_slot = next(
        (slot for slot in matching_slots if slot["slot_key"] == slot_key),
        None,
    )
    if not selected_slot:
        raise BookingError("That time is no longer available. Please choose another one.")

    end_at = datetime.fromisoformat(selected_slot["end"])
    if timezone.is_naive(end_at):
        end_at = timezone.make_aware(end_at, timezone.get_current_timezone())

    with transaction.atomic():
        existing = Appointment.objects.filter(
            client=client,
            creator=creator,
            date=date_obj,
            status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]
        ).exists()
        if existing:
            raise BookingError("You already have an active booking with this creator on this date. Please choose a different date.")

        appointment = Appointment.objects.create(
            client=client,
            creator=creator,
            date=date_obj,
            time=timezone.localtime(start_at).time(),
            message=message,
            status=Appointment.Status.PENDING,
        )
        
        BookingHold.objects.create(
            event_type=event_type,
            client=client,
            appointment=appointment,
            start_at=start_at,
            end_at=end_at,
            status=BookingHold.Status.BOOKED,
            expires_at=timezone.now() + timedelta(minutes=15),
        )
        return appointment


def reschedule_appointment_to_slot(appointment, slot_key, event_type):
    """
    Move a confirmed appointment to a new slot_key (legacy or generated).
    Releases the previous AvailabilitySlot when present.
    """
    creator = appointment.creator
    client = appointment.client

    if appointment.status != Appointment.Status.CONFIRMED:
        raise BookingError("Only confirmed appointments can be rescheduled.")

    if slot_key and slot_key.isdigit():
        slot_key = f"legacy:{slot_key}"

    if not slot_key:
        raise BookingError("Please select a new time slot.")

    with transaction.atomic():
        appointment = Appointment.objects.select_for_update().get(pk=appointment.pk)
        old_slot = appointment.slot

        if slot_key.startswith("legacy:"):
            slot_id = slot_key.split(":", 1)[1]
            try:
                new_slot = AvailabilitySlot.objects.select_for_update().get(
                    id=slot_id,
                    creator=creator,
                )
            except AvailabilitySlot.DoesNotExist as exc:
                raise BookingError("That time slot is no longer available.") from exc

            if new_slot.is_booked and (not old_slot or old_slot.id != new_slot.id):
                raise BookingError("That slot has already been booked.")

            conflict = Appointment.objects.filter(
                client=client,
                creator=creator,
                date=new_slot.date,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).exclude(pk=appointment.pk).exists()
            if conflict:
                raise BookingError("You already have an active booking with this creator on that date.")

            if old_slot and old_slot.id != new_slot.id:
                old_slot.is_booked = False
                old_slot.save(update_fields=["is_booked"])

            appointment.date = new_slot.date
            appointment.time = new_slot.start_time
            appointment.slot = new_slot
            appointment.save(update_fields=["date", "time", "slot", "updated_at"])

            new_slot.is_booked = True
            new_slot.save(update_fields=["is_booked"])

            start_at = timezone.make_aware(datetime.combine(new_slot.date, new_slot.start_time))
            end_at = timezone.make_aware(datetime.combine(new_slot.date, new_slot.end_time))
        else:
            try:
                start_at = parse_generated_slot_datetime(slot_key)
            except (ValueError, TypeError) as exc:
                raise BookingError("Please select a valid time.") from exc

            date_obj = timezone.localtime(start_at).date()
            matching_slots = available_slots_for_date(
                event_type,
                date_obj,
                exclude_appointment_id=appointment.pk,
            )
            selected_slot = next(
                (slot for slot in matching_slots if slot["slot_key"] == slot_key),
                None,
            )
            if not selected_slot:
                raise BookingError("That time is no longer available. Please choose another one.")

            conflict = Appointment.objects.filter(
                client=client,
                creator=creator,
                date=date_obj,
                status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED],
            ).exclude(pk=appointment.pk).exists()
            if conflict:
                raise BookingError("You already have an active booking with this creator on that date.")

            if old_slot:
                old_slot.is_booked = False
                old_slot.save(update_fields=["is_booked"])

            end_at = datetime.fromisoformat(selected_slot["end"])
            if timezone.is_naive(end_at):
                end_at = timezone.make_aware(end_at, timezone.get_current_timezone())

            appointment.date = date_obj
            appointment.time = timezone.localtime(start_at).time()
            appointment.slot = None
            appointment.save(update_fields=["date", "time", "slot", "updated_at"])

        hold = getattr(appointment, "booking_hold", None)
        if hold:
            hold.start_at = start_at
            hold.end_at = end_at
            hold.status = BookingHold.Status.BOOKED
            hold.save(update_fields=["start_at", "end_at", "status", "updated_at"])

        return appointment


def initiate_mpesa_checkout(appointment, phone_number):
    """
    Formats the phone number, calls M-Pesa STK Push API,
    and updates/creates the pending payment record.
    """
    phone_number = phone_number.replace('+', '').strip()
    if phone_number.startswith('0'):
        phone_number = '254' + phone_number[1:]

    from payments.providers.mpesa import MpesaService
    mpesa = MpesaService()

    try:
        response = mpesa.stk_push(
            phone_number=phone_number,
            amount=appointment.amount_due,
            account_reference=f"Appt-{appointment.id}"
        )

        if response.get('ResponseCode') == '0':
            Payment.objects.update_or_create(
                appointment=appointment,
                defaults={
                    'amount': appointment.amount_due,
                    'transaction_code': f"PENDING-{response.get('CheckoutRequestID')}",
                    'phone_number': phone_number,
                    'checkout_request_id': response.get('CheckoutRequestID'),
                    'status': Payment.Status.PENDING
                }
            )
            return True, f"M-Pesa prompt sent to {phone_number}. Please enter your PIN."
        else:
            error_msg = (
                response.get('ResponseDescription') 
                or response.get('errorMessage') 
                or response.get('customerMessage') 
                or str(response)
            )
            logger.error(f"M-Pesa STK Push Failed: {response}")
            return False, f"Failed to initiate payment: {error_msg}"
            
    except Exception as e:
        logger.exception("M-Pesa connection exception")
        return False, f"Error connecting to M-Pesa: {str(e)}"


def process_mpesa_callback(data, *, cancel_appointment_on_failure=False):
    """
    Compatibility wrapper delegating callback orchestration to payments domain.
    """
    from payments.callbacks import process_appointment_mpesa_callback

    return process_appointment_mpesa_callback(
        data,
        cancel_appointment_on_failure=cancel_appointment_on_failure,
    )


def expire_stale_pending_appointments():
    """
    Auto-expire PENDING appointments older than 30 minutes (unpaid).
    Called from management command or celery task.
    """
    cutoff = timezone.now() - timedelta(minutes=30)
    stale = Appointment.objects.filter(
        status=Appointment.Status.PENDING,
        created_at__lt=cutoff
    ).select_related('slot')

    count = 0
    with transaction.atomic():
        for appointment in stale:
            appointment.status = Appointment.Status.CANCELLED
            appointment.save(update_fields=['status'])
            if appointment.slot:
                appointment.slot.is_booked = False
                appointment.slot.save(update_fields=['is_booked'])
            if hasattr(appointment, 'booking_hold'):
                appointment.booking_hold.status = BookingHold.Status.EXPIRED
                appointment.booking_hold.save(update_fields=['status', 'updated_at'])
            count += 1
    return count
