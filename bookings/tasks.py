"""
Celery tasks for the bookings app.

Extracted from core/tasks.py during domain decomposition.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


# ==========================================
# APPOINTMENT REMINDER
# ==========================================

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_appointment_reminder(self, appointment_id):
    """
    Send appointment reminder 24 hours before scheduled time.
    Retries up to 3 times with 60-second delay on failure.

    Args:
        appointment_id: ID of the Appointment
    """
    from bookings.models import Appointment
    from community.tasks import send_email_async

    try:
        appointment = Appointment.objects.select_related('client', 'creator__user').get(id=appointment_id)

        # Send reminder to client
        send_email_async.delay(
            subject='Appointment Reminder - Ujuzi.Space',
            message=f'Reminder: You have an appointment tomorrow at {appointment.time} with {appointment.creator.user.get_full_name()}.',
            recipient_list=[appointment.client.email],
        )

        # Send reminder to creator
        send_email_async.delay(
            subject='Appointment Reminder - Ujuzi.Space',
            message=f'Reminder: You have an appointment tomorrow at {appointment.time} with {appointment.client.get_full_name()}.',
            recipient_list=[appointment.creator.user.email],
        )

        logger.info("Sent reminders for appointment %s", appointment_id)
        return f"Sent reminders for appointment {appointment_id}"

    except Appointment.DoesNotExist:
        logger.error("Appointment %s not found", appointment_id)
        return f"Appointment {appointment_id} not found"

    except Exception as exc:
        logger.error("Appointment reminder failed for %s: %s", appointment_id, exc, exc_info=True)
        raise self.retry(exc=exc) from exc