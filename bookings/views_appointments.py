import json
import logging
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django_ratelimit.decorators import ratelimit

from bookings.models import Appointment
from bookings.selectors import (
    client_appointments_for_user,
    get_checkout_appointment_or_404,
    get_client_appointment_or_404,
    get_creator_appointment_or_404,
    get_creator_profile_or_404,
    get_participant_appointment_or_404,
    payment_history_for_client,
)
from bookings.services import (
    BookingError,
    availability_summary_for_range,
    available_slots_for_range,
    create_appointment_from_slot,
    expire_stale_booking_holds,
    get_or_create_default_event_type,
    get_or_create_service_event_type,
    initiate_mpesa_checkout,
    reschedule_appointment_to_slot,
)
from common.idempotency import single_flight_post
from community.emails import EmailService
from community.notifications import create_notification
from profiles.forms import ReviewForm
from users.models import User

logger = logging.getLogger(__name__)

@login_required
def payment_history_view(request):
    """View payment history for clients."""
    return render(request, 'payments/history.html', {'payments': payment_history_for_client(request.user)})


@login_required
def book_appointment_view(request, creator_id):
    """
    Handle appointment booking.
    """
    if request.user.role != User.Role.CLIENT:
        messages.error(request, "Only clients can book appointments.")
        return redirect('creator_detail', pk=creator_id)

    creator = get_creator_profile_or_404(creator_id)
    service_slug = request.POST.get('service') or request.GET.get('service') or ''
    event_type = get_or_create_service_event_type(creator, service_slug)
    expire_stale_booking_holds()

    if request.method == 'POST':
        slot_key = request.POST.get('slot_key') or request.POST.get('slot_id')
        message = request.POST.get('message', '')
        if slot_key and slot_key.isdigit():
            slot_key = f"legacy:{slot_key}"

        if slot_key:
            try:
                appointment = create_appointment_from_slot(
                    client=request.user,
                    creator=creator,
                    slot_key=slot_key,
                    message=message,
                    event_type=event_type
                )
                return redirect('checkout', appointment_id=appointment.id)
            except BookingError as exc:
                messages.error(request, str(exc))
            except Exception as e:
                logger.error(f"Booking error: {e}")
                messages.error(request, "An error occurred while booking. Please try again.")
        else:
            messages.error(request, "Please select a time slot.")

    start_date = timezone.localdate()
    end_date = start_date + timedelta(days=event_type.booking_window_days)
    slots = available_slots_for_range(event_type, start_date, end_date)
    summary = availability_summary_for_range(event_type, start_date, end_date)
    booked_dates = [day["date"] for day in summary if day["status"] == "booked"]
    booking_fee = event_type.price if event_type.price is not None else creator.hourly_rate

    return render(request, 'appointments/book_calendar.html', {
        'creator': creator,
        'event_type': event_type,
        'events': json.dumps(slots),
        'slots_json': json.dumps(slots),
        'availability_summary': json.dumps(summary),
        'booked_dates': json.dumps(sorted(booked_dates)),
        'booking_fee': booking_fee,
        'service_slug': service_slug,
        'timezone_label': timezone.get_current_timezone_name(),
    })


@login_required
@ratelimit(key='user', rate='5/m', method='POST', block=True)
@single_flight_post("appointment-checkout", redirect_to=lambda request, appointment_id: reverse("checkout", args=[appointment_id]))
def checkout_view(request, appointment_id):
    """
    Handle payment for appointment.
    """
    appointment = get_checkout_appointment_or_404(appointment_id, request.user)

    if appointment.status != Appointment.Status.PENDING:
        return redirect('client_appointments')

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        if phone_number:
            success, message = initiate_mpesa_checkout(appointment, phone_number)
            if success:
                messages.success(request, message)
                return redirect('client_appointments')
            else:
                messages.error(request, message)
        else:
            messages.error(request, "Please enter a phone number.")

    return render(request, 'appointments/checkout.html', {
        'appointment': appointment
    })

@login_required
def client_appointments_view(request):
    """
    List of appointments for the client.
    """
    status_filter = request.GET.get('status')
    appointments = client_appointments_for_user(request.user, status_filter)

    return render(request, 'appointments/client_list.html', {
        'appointments': appointments,
        'filter': status_filter
    })

@login_required
def delete_appointment_view(request, appointment_id):
    """
    Cancel an appointment (soft cancel with slot release).
    Keeps the record for history. Only allows cancelling PENDING/CONFIRMED.
    Notifies the creator via email + in-app alert.
    """
    if request.method != 'POST':
        messages.error(request, "Invalid request method.")
        return redirect('client_appointments')

    appointment = get_client_appointment_or_404(appointment_id, request.user)

    if appointment.status not in [Appointment.Status.PENDING, Appointment.Status.CONFIRMED]:
        messages.error(request, "Only pending or confirmed appointments can be cancelled.")
        return redirect('client_appointments')

    creator_user = appointment.creator.user
    client_name = appointment.client.get_full_name() or appointment.client.username
    appt_pk = appointment.pk
    appt_date = appointment.date
    appt_time = appointment.time

    with transaction.atomic():
        appointment.status = Appointment.Status.CANCELLED
        appointment.save()

        # Release the slot so others can book it
        if appointment.slot:
            appointment.slot.is_booked = False
            appointment.slot.save()

    # Alerts after successful cancel (in-app for creator + email to both)
    try:
        create_notification(
            recipient=creator_user,
            title="Appointment Cancelled",
            message=(
                f"{client_name} cancelled the appointment for "
                f"{appt_date} at {appt_time.strftime('%I:%M %p')}."
            ),
            link=reverse('appointment_detail', args=[appt_pk]),
        )
    except Exception as e:
        logger.error(f"Failed to create creator cancellation notification: {e}")

    try:
        EmailService.send_appointment_cancelled(appointment, cancelled_by='client')
    except Exception as e:
        logger.error(f"Failed to send cancellation email: {e}")

    messages.success(request, "Appointment cancelled successfully.")
    return redirect('client_appointments')


@login_required
def creator_cancel_appointment_view(request, appointment_id):
    """
    Creator cancels an appointment (PENDING or CONFIRMED).
    """
    if request.method != 'POST':
        return redirect('creator_appointments')

    if not request.user.is_creator:
        messages.error(request, "Permission denied.")
        return redirect('creator_appointments')

    appointment = get_creator_appointment_or_404(appointment_id, request.user)

    if appointment.status not in [Appointment.Status.PENDING, Appointment.Status.CONFIRMED]:
        messages.error(request, "Only pending or confirmed appointments can be cancelled.")
        return redirect('creator_appointments')

    client_user = appointment.client
    creator_name = appointment.creator.user.get_full_name() or appointment.creator.user.username
    appt_pk = appointment.pk
    appt_date = appointment.date
    appt_time = appointment.time

    with transaction.atomic():
        appointment.status = Appointment.Status.CANCELLED
        reason = request.POST.get('reason', '').strip()
        if reason:
            appointment.cancellation_reason = reason
        appointment.save()

        if appointment.slot:
            appointment.slot.is_booked = False
            appointment.slot.save()

    try:
        create_notification(
            recipient=client_user,
            title="Appointment Cancelled",
            message=(
                f"{creator_name} cancelled your appointment for "
                f"{appt_date} at {appt_time.strftime('%I:%M %p')}."
            ),
            link=reverse('appointment_detail', args=[appt_pk]),
        )
    except Exception as e:
        logger.error(f"Failed to create client cancellation notification: {e}")

    try:
        EmailService.send_appointment_cancelled(appointment, cancelled_by='creator')
    except Exception as e:
        logger.error(f"Failed to send cancellation email: {e}")

    messages.success(request, "Appointment cancelled successfully.")
    return redirect('appointment_detail', appointment_id=appointment_id)


@login_required
def creator_accept_appointment_view(request, appointment_id):
    """
    Creator manually accepts a pending appointment.
    """
    if request.method != 'POST':
        return redirect('appointment_detail', appointment_id=appointment_id)

    if not request.user.is_creator:
        messages.error(request, "Permission denied.")
        return redirect('creator_appointments')

    appointment = get_creator_appointment_or_404(appointment_id, request.user)

    if appointment.status != Appointment.Status.PENDING:
        messages.error(request, "Only pending appointments can be accepted.")
        return redirect('appointment_detail', appointment_id=appointment_id)

    with transaction.atomic():
        appointment.status = Appointment.Status.CONFIRMED
        import uuid
        appointment.meeting_link = f"https://meet.jit.si/UjuziSpace-{uuid.uuid4()}"
        appointment.save()
        creator_name = appointment.creator.user.get_full_name() or appointment.creator.user.username
        transaction.on_commit(lambda: create_notification(
            recipient=appointment.client,
            title="Appointment Accepted",
            message=f"{creator_name} accepted your appointment for {appointment.date} at {appointment.time}.",
            link=f"/appointments/{appointment.pk}/detail/",
        ))

        try:
            EmailService.send_appointment_confirmed(appointment)
        except Exception as e:
            logger.error(f"Failed to send confirmation email: {e}")

    messages.success(request, "Appointment accepted successfully.")
    return redirect('appointment_detail', appointment_id=appointment_id)


@login_required
def reschedule_appointment_view(request, appointment_id):
    """
    Client reschedules a CONFIRMED appointment to a different slot.
    Releases old slot, books new one.
    """
    appointment = get_client_appointment_or_404(appointment_id, request.user)

    if appointment.status != Appointment.Status.CONFIRMED:
        messages.error(request, "Only confirmed appointments can be rescheduled.")
        return redirect('client_appointments')

    creator = appointment.creator
    event_type = get_or_create_default_event_type(creator)

    if request.method == 'POST':
        slot_key = request.POST.get('slot_key') or request.POST.get('slot_id')
        try:
            updated = reschedule_appointment_to_slot(appointment, slot_key, event_type)
            try:
                EmailService.send_appointment_rescheduled(updated)
            except Exception as e:
                logger.error(f"Failed to send reschedule email: {e}")
            messages.success(
                request,
                f"Appointment rescheduled to {updated.date} at {updated.time.strftime('%I:%M %p')}.",
            )
            return redirect('client_appointments')
        except BookingError as exc:
            messages.error(request, str(exc))
            return redirect('reschedule_appointment', appointment_id=appointment_id)
        except Exception as e:
            logger.error(f"Reschedule error: {e}")
            messages.error(request, "An error occurred. Please try again.")
            return redirect('reschedule_appointment', appointment_id=appointment_id)

    return render(request, 'appointments/reschedule.html', {
        'appointment': appointment,
        'creator': creator,
        'slots_api_url': reverse('creator_api_available_slots'),
    })


@login_required
def appointment_detail_view(request, appointment_id):
    """
    Detailed view of a single appointment for either participant.
    """
    appointment = get_participant_appointment_or_404(appointment_id, request.user)

    is_client = request.user == appointment.client
    is_creator = request.user.is_creator and appointment.creator.user == request.user

    if not (is_client or is_creator):
        messages.error(request, "Permission denied.")
        return redirect('home')

    return render(request, 'appointments/detail.html', {
        'appointment': appointment,
        'is_client': is_client,
        'is_creator': is_creator,
    })

@login_required
def creator_delete_appointment_view(request, appointment_id):
    """
    Allow creators to silently remove cancelled appointments from their dashboard.
    """
    if not request.user.is_creator:
        messages.error(request, "Permission denied. Only creators can delete appointments.")
        return redirect('home')

    appointment = get_creator_appointment_or_404(appointment_id, request.user)

    if appointment.status != Appointment.Status.CANCELLED:
        messages.error(request, "You can only delete cancelled appointments.")
        return redirect('creator_appointments')

    # Execute delete directly, as we only allow POSTs to this route via template forms
    appointment.delete()
    messages.success(request, "Appointment record deleted successfully.")
    
    return redirect('creator_appointments')


@login_required
def submit_review_view(request, appointment_id):
    """
    Submit a review for a completed appointment.
    """
    appointment = get_client_appointment_or_404(appointment_id, request.user, include_review=True)

    # 1. Validation Logic
    if appointment.status != Appointment.Status.COMPLETED:
        messages.error(request, "You can only review completed appointments.")
        return redirect('client_appointments')

    if hasattr(appointment, 'review'):
        messages.error(request, "You have already reviewed this appointment.")
        return redirect('client_appointments')

    # 2. Handle Form
    if request.method == 'POST':
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.appointment = appointment
            review.save()

            # Recalculate creator's rating
            if appointment.creator:
               appointment.creator.recalculate_rating()

            messages.success(request, "Thank you! Your review has been posted.")
            return redirect('client_appointments')
    else:
        form = ReviewForm()

    return render(request, 'reviews/submit.html', {
        'form': form,
        'appointment': appointment
    })



@login_required
def video_call_view(request, appointment_id):
    """
    Secure Video Meeting Room.
    """
    appointment = get_participant_appointment_or_404(appointment_id, request.user)

    # Security: Verify User is Participant
    is_client = request.user == appointment.client
    is_creator = request.user.is_creator and appointment.creator.user == request.user

    if not (is_client or is_creator):
        messages.error(request, "Access Denied: You are not a participant in this meeting.")
        return redirect('home')

    if not appointment.meeting_link:
        messages.error(request, "Meeting link not available yet.")
        return redirect('home')

    # Extract room name from link
    room_name = appointment.meeting_link.split('/')[-1]

    return render(request, 'appointments/video_call.html', {
        'room_name': room_name,
        'appointment': appointment
    })


