"""Payment-domain events and side-effect orchestration."""

from common.domain_events import DomainEvent, publish, register
from payments.models import Payment


def request_notification(*, recipient_id, title, message, link=None, source="payments"):
    publish(
        DomainEvent(
            type="notification.requested",
            source=source,
            payload={
                "recipient_id": recipient_id,
                "title": title,
                "message": message,
                "link": link,
            },
        ),
    )


def notify_milestone_release_requested(*, milestone, user):
    request_notification(
        recipient_id=milestone.job.client_id,
        title="Work Submitted for Review",
        message=f"{user.get_full_name()} submitted work for '{milestone.title}'.",
        link=f"/jobs/{milestone.job.id}/milestones/",
        source="payments.milestone.release_requested",
    )


def notify_milestone_funds_released(*, milestone, net_amount):
    request_notification(
        recipient_id=milestone.job.assigned_to_id,
        title="Funds Released!",
        message=f"Client approved work for '{milestone.title}'. KES {net_amount:,.2f} released to your wallet!",
        link="/dashboard/wallet/",
        source="payments.milestone.funds_released",
    )


@register("appointment.payment.completed")
def handle_appointment_payment_completed(event):
    """Credit creator wallet when an appointment payment is confirmed."""
    payment_id = event.payload.get("payment_id")
    if not payment_id:
        return

    payment = Payment.objects.select_related("appointment").get(pk=payment_id)

    from payments.services import AppointmentPaymentService

    AppointmentPaymentService.credit_creator_wallet(
        appointment=payment.appointment,
        payment=payment,
    )
