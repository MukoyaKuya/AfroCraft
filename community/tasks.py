"""
Celery tasks for the community app.

Extracted from core/tasks.py during domain decomposition.
Includes send_email_async as the shared email dispatch utility.
"""

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


# ==========================================
# EMAIL DISPATCH (shared utility)
# ==========================================

@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_email_async(self, subject, message, recipient_list, from_email=None, html_message=None):
    """
    Send emails asynchronously to avoid blocking web requests.
    Retries up to 3 times with 60-second delays on failure.

    Args:
        subject: Email subject line
        message: Email body (plain text or HTML)
        recipient_list: List of recipient email addresses
        from_email: From email address (optional, uses default)
    """
    try:
        from_email = from_email or settings.DEFAULT_FROM_EMAIL
        send_mail(
            subject=subject,
            message=message,
            from_email=from_email,
            recipient_list=recipient_list,
            html_message=html_message,
            fail_silently=False,
        )
        logger.info(f"Email sent to {len(recipient_list)} recipients: {subject}")
        return f"Sent to {len(recipient_list)} recipients"
    except Exception as exc:
        logger.error(f"Email send failed: {exc}")
        raise self.retry(exc=exc) from exc


# ==========================================
# NOTIFICATION DIGEST
# ==========================================

@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def send_notification_digest(self):
    """
    Send daily notification digest to users.
    Runs daily at 9 AM via Celery Beat.
    Retries up to 2 times with 60-second delay on failure.
    """
    from users.models import User

    try:
        # Get users with unread notifications
        users_with_notifications = User.objects.filter(
            notifications__is_read=False
        ).distinct()

        sent_count = 0

        for user in users_with_notifications:
            unread_count = user.notifications.filter(is_read=False).count()

            if unread_count > 0:
                send_email_async.delay(
                    subject=f'You have {unread_count} unread notifications - Ujuzi.Space',
                    message=f'Visit Ujuzi.Space to check your {unread_count} unread notifications.',
                    recipient_list=[user.email],
                )
                sent_count += 1

        logger.info("Sent notification digest to %d users", sent_count)
        return f"Sent to {sent_count} users"

    except Exception as exc:
        logger.error("Notification digest failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc) from exc
