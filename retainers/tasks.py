"""
Celery tasks for the retainers app.

Extracted from core/tasks.py during domain decomposition.
"""

import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


# ==========================================
# RETAINER SUBSCRIPTION EXPIRY
# ==========================================

@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def expire_retainer_subscriptions(self):
    """
    Mark expired RetainerSubscriptions as EXPIRED.
    Run daily via Celery Beat.
    Retries up to 2 times with 30-second delay on failure.
    """
    try:
        from retainers.models import RetainerSubscription
        expired_count = RetainerSubscription.objects.filter(
            status=RetainerSubscription.Status.ACTIVE,
            expires_at__lt=timezone.now()
        ).update(status=RetainerSubscription.Status.EXPIRED)
        logger.info("[Retainer] Expired %d retainer subscriptions.", expired_count)
        return f"Expired {expired_count} subscriptions"
    except Exception as exc:
        logger.error("[Retainer] Failed to expire subscriptions: %s", exc, exc_info=True)
        raise self.retry(exc=exc) from exc
