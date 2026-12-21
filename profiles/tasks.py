"""
Celery tasks for the profiles app.

Extracted from core/tasks.py during domain decomposition.
"""

import logging

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


# ==========================================
# RATING RECALCULATION
# ==========================================

@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def recalculate_creator_ratings(self):
    """
    Recalculate ratings for all creator profiles.
    Runs daily at 4 AM via Celery Beat.
    Retries up to 2 times with 60-second delay on failure.
    """
    from profiles.models import CreatorProfile

    try:
        creators = CreatorProfile.objects.all()
        updated_count = 0
        error_count = 0

        for creator in creators:
            try:
                creator.recalculate_rating()
                updated_count += 1
            except Exception as e:
                logger.error("Failed to update rating for creator %s: %s", creator.id, e)
                error_count += 1
                continue

        logger.info("Updated ratings for %d creators (%d errors)", updated_count, error_count)
        return f"Updated {updated_count} creator ratings ({error_count} errors)"

    except Exception as exc:
        logger.error("Rating recalculation task failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc) from exc


# ==========================================
# SPONSORSHIP EXPIRY
# ==========================================

@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def expire_old_sponsorships(self):
    """
    Mark expired sponsorships as inactive.
    Runs daily at 12:30 AM via Celery Beat.
    Retries up to 2 times with 30-second delay on failure.
    """
    from profiles.models import CreatorProfile

    try:
        expired = CreatorProfile.objects.filter(
            is_sponsored=True,
            sponsorship_expiry__lt=timezone.now()
        )

        updated_count = expired.update(is_sponsored=False)

        logger.info("Expired %d sponsorships", updated_count)
        return f"Expired {updated_count} sponsorships"

    except Exception as exc:
        logger.error("Sponsorship expiry task failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc) from exc
