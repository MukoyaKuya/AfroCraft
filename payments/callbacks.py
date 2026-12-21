"""Payments-owned orchestration for appointment M-Pesa callback processing."""

import logging
import uuid

from django.db import transaction

from bookings.models import Appointment, BookingHold
from common.domain_events import DomainEvent, publish
from community.emails import EmailService
from payments.models import Payment
from payments.providers.mpesa import callback_amount_matches, callback_metadata_value, callback_succeeded

logger = logging.getLogger(__name__)


def process_appointment_mpesa_callback(data, *, cancel_appointment_on_failure=False):
    """Process M-Pesa callback payload for appointment payments."""
    checkout_request_id = data.get("CheckoutRequestID")
    result_code = data.get("ResultCode")
    appointment_to_email = None

    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("appointment")
            .filter(checkout_request_id=checkout_request_id)
            .first()
        )
        if not payment:
            logger.warning(
                "SECURITY WARNING: Callback received for unknown CheckoutRequestID: %s",
                checkout_request_id,
            )
            return False, "Payment not found", 404

        if payment.status in (Payment.Status.COMPLETED, Payment.Status.FAILED):
            return True, "already_processed", 200

        if callback_succeeded(data):
            amount = callback_metadata_value(data, "Amount")
            if not callback_amount_matches(data, payment.amount):
                logger.warning(
                    "SECURITY ALERT: Payment amount mismatch! Expected %s, got %s",
                    payment.amount,
                    amount,
                )
                # Keep the attempt pending so a malformed or spoofed callback
                # cannot consume it. A valid provider callback can still retry.
                return False, "Amount mismatch; payment remains pending", 409

            payment.status = Payment.Status.COMPLETED
            # Daraja's status query verifies the checkout result, but does not
            # verify callback metadata such as a receipt number.
            payment.receipt_number = ""
            payment.save(update_fields=["status", "receipt_number"])

            appointment = payment.appointment
            appointment.status = Appointment.Status.CONFIRMED
            appointment.meeting_link = f"https://meet.jit.si/UjuziSpace-{uuid.uuid4()}"
            appointment.save(update_fields=["status", "meeting_link"])

            if hasattr(appointment, "booking_hold"):
                hold = appointment.booking_hold
                hold.status = BookingHold.Status.BOOKED
                hold.save(update_fields=["status", "updated_at"])

            appointment_to_email = appointment

            publish(
                DomainEvent(
                    type="appointment.payment.completed",
                    source="payments.callbacks.process_appointment_mpesa_callback",
                    payload={
                        "appointment_id": appointment.id,
                        "payment_id": payment.id,
                    },
                )
            )

        else:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status"])
            if cancel_appointment_on_failure:
                appointment = payment.appointment
                if appointment.status == Appointment.Status.PENDING:
                    appointment.status = Appointment.Status.CANCELLED
                    appointment.cancellation_reason = f"M-Pesa payment failed (Code {result_code})"
                    appointment.save(update_fields=["status", "cancellation_reason"])
            return True, "failed_recorded", 200

    if appointment_to_email is not None:
        try:
            EmailService.send_appointment_confirmed(appointment_to_email)
        except Exception:
            logger.exception("Failed to send appointment confirmation email")

    return True, "ok", 200
