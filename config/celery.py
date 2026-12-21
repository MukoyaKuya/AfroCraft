"""
Celery Configuration for Ujuzi.Space

Configures Celery for background task processing, including:
- Email sending
- M-Pesa payment callbacks
- Scheduled tasks (rating recalculation, cleanup)
- Report generation
"""

import logging
import os

from celery import Celery
from celery.schedules import crontab
from celery.signals import task_failure, task_postrun, task_prerun, task_retry, worker_ready

from common.observability import increment_counter

logger = logging.getLogger(__name__)

# Enforce explicit settings module check
settings_module = os.environ.get('DJANGO_SETTINGS_MODULE')
valid_settings = {'config.settings.dev', 'config.settings.test', 'config.settings.prod'}
if not settings_module or settings_module not in valid_settings:
    from django.core.exceptions import ImproperlyConfigured
    raise ImproperlyConfigured(
        f"DJANGO_SETTINGS_MODULE must be explicitly set to one of {sorted(list(valid_settings))}.\n"
        f"Currently got: {settings_module!r}.\n"
        "To resolve, set the environment variable prior to running Celery."
    )

# Create Celery app
app = Celery('ujuzi')

# Make this app the default so ``@shared_task`` and ``current_app``
# resolve to the same instance.
app.set_current()

# Load config from Django settings with CELERY_ prefix
app.config_from_object('django.conf:settings', namespace='CELERY')

# ==========================================
# PERIODIC TASKS (Celery Beat Schedule)
# ==========================================
# NOTE: ``app.autodiscover_tasks()`` is intentionally NOT called here.
# Task modules are explicitly imported from ``sitewide.apps.SitewideConfig.ready()``
# after Django's app registry is fully initialized.  Calling autodiscovery at
# celery.py module-import time has caused shared-task registration gaps.

app.conf.beat_schedule = {
    # Clean up old content hashes (spam detection)
    'cleanup-old-content-hashes': {
        'task': 'security.tasks.cleanup_old_content_hashes',
        'schedule': crontab(hour=3, minute=0),  # 3 AM daily
    },

    # Recalculate all creator ratings
    'recalculate-creator-ratings': {
        'task': 'profiles.tasks.recalculate_creator_ratings',
        'schedule': crontab(hour=4, minute=0),  # 4 AM daily
    },

    # Check for expired sponsorships
    'expire-old-sponsorships': {
        'task': 'profiles.tasks.expire_old_sponsorships',
        'schedule': crontab(hour=0, minute=30),  # 12:30 AM daily
    },

    # Send pending notifications digest
    'send-notification-digest': {
        'task': 'community.tasks.send_notification_digest',
        'schedule': crontab(hour=9, minute=0),  # 9 AM daily
    },

    # Expire unpaid retainer subscriptions
    'expire-retainer-subscriptions': {
        'task': 'retainers.tasks.expire_retainer_subscriptions',
        'schedule': crontab(hour=1, minute=0),  # 1 AM daily
    },

    # Reconcile pending M-Pesa payments (every 10 minutes)
    'reconcile-pending-mpesa-payments': {
        'task': 'payments.tasks.reconcile_pending_mpesa_payments',
        'schedule': crontab(minute='*/10'),  # Every 10 minutes
    },
    'reconcile-pending-asset-purchases': {
        'task': 'marketplace.tasks.reconcile_pending_asset_purchases',
        'schedule': crontab(minute='*/10'),
    },
    'cleanup-expired-document-reviews': {
        'task': 'documents.tasks.cleanup_expired_document_reviews',
        'schedule': crontab(hour=2, minute=15),
    },
}

# ==========================================
# CELERY TASK CONFIGURATION
# ==========================================
app.conf.task_routes = {
    # Route email tasks to 'email' queue for better control
    'community.tasks.send_email_async': {'queue': 'email'},

    # Route payment callbacks to 'payments' queue (high priority)
    'payments.tasks.process_payment_callback': {'queue': 'payments'},
    'payments.tasks.reconcile_pending_mpesa_payments': {'queue': 'payments'},
    'marketplace.tasks.reconcile_pending_asset_purchases': {'queue': 'payments'},

    # User-facing notifications
    'bookings.tasks.send_appointment_reminder': {'queue': 'notifications'},
    'community.tasks.send_notification_digest': {'queue': 'notifications'},

    # Periodic housekeeping
    'profiles.tasks.recalculate_creator_ratings': {'queue': 'cleanup'},
    'profiles.tasks.expire_old_sponsorships': {'queue': 'cleanup'},
    'retainers.tasks.expire_retainer_subscriptions': {'queue': 'cleanup'},
    'security.tasks.cleanup_old_content_hashes': {'queue': 'cleanup'},

    # Default queue for other tasks. Routing lives here only: a task-level
    # ``queue=`` attribute is deprecated in Celery and overrides these routes.
    '*': {'queue': 'default'},
}

# Task result expiration (7 days)
app.conf.result_expires = 60 * 60 * 24 * 7

# Task retry policy
app.conf.task_acks_late = True  # Only ack after task is completed
app.conf.worker_prefetch_multiplier = 1  # Prevent task hoarding


def _task_tags(sender=None, task_id=None, **kwargs):
    task_name = getattr(sender, "name", None) or str(sender or "unknown")
    return {"task": task_name}


@task_prerun.connect
def _observe_task_prerun(sender=None, task_id=None, **kwargs):
    tags = _task_tags(sender=sender, task_id=task_id)
    increment_counter("celery.task.started", tags=tags)
    logger.info("Celery task started task=%s task_id=%s", tags["task"], task_id)


@task_postrun.connect
def _observe_task_postrun(sender=None, task_id=None, state=None, **kwargs):
    tags = _task_tags(sender=sender, task_id=task_id)
    tags["state"] = state or "unknown"
    increment_counter("celery.task.finished", tags=tags)
    logger.info("Celery task finished task=%s task_id=%s state=%s", tags["task"], task_id, tags["state"])


@task_retry.connect
def _observe_task_retry(sender=None, request=None, reason=None, **kwargs):
    tags = _task_tags(sender=sender, task_id=getattr(request, "id", None))
    increment_counter("celery.task.retry", tags=tags)
    logger.warning(
        "Celery task retry task=%s task_id=%s reason=%s",
        tags["task"],
        getattr(request, "id", None),
        reason,
    )


@task_failure.connect
def _observe_task_failure(sender=None, task_id=None, exception=None, **kwargs):
    tags = _task_tags(sender=sender, task_id=task_id)
    increment_counter("celery.task.failed", tags=tags)
    logger.error(
        "Celery task failed task=%s task_id=%s exception=%s",
        tags["task"],
        task_id,
        exception,
    )


@worker_ready.connect
def _observe_worker_ready(sender=None, **kwargs):
    increment_counter("celery.worker.ready")
    logger.info("Celery worker ready sender=%s", sender)


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task to test Celery configuration"""
    logger.debug("Celery debug task request=%r", self.request)
