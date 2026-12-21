"""
Celery tasks for the security app.

Extracted from core/tasks.py during domain decomposition.
"""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


# ==========================================
# CONTENT HASH CLEANUP
# ==========================================

@shared_task(bind=True, max_retries=2, default_retry_delay=30)
def cleanup_old_content_hashes(self):
    """
    Delete content hashes older than 24 hours (spam detection).
    Runs daily at 3 AM via Celery Beat.
    Retries up to 2 times with 30-second delay on failure.
    """
    try:
        from security.models import ContentHash

        cutoff = timezone.now() - timedelta(hours=24)
        deleted_count, _ = ContentHash.objects.filter(created_at__lt=cutoff).delete()

        logger.info("Cleaned up %d old content hashes", deleted_count)
        return f"Deleted {deleted_count} hashes"

    except Exception as exc:
        logger.error("Content hash cleanup failed: %s", exc, exc_info=True)
        raise self.retry(exc=exc) from exc


# ==========================================
# ASYNCHRONOUS FILE SCANNING & SANITIZATION
# ==========================================

@shared_task(bind=True, max_retries=3, default_retry_delay=10)
def scan_and_sanitize_file_async(self, app_label, model_name, object_id, file_field_name, follow_up_task=None):
    """
    Asynchronous Celery task wrapper for ClamAV antivirus scanning and PDF sanitization.
    Offloads heavy I/O and ClamAV daemon socket communication from HTTP worker threads.

    Args:
        app_label: Django app label (e.g., 'documents')
        model_name: Model name (e.g., 'Document')
        object_id: Primary key of the model instance
        file_field_name: Name of the FileField/ImageField on the model (e.g., 'file')
        follow_up_task: Optional dotted path to a Celery task to trigger if scan is clean
    """
    from django.apps import apps
    from django.core.exceptions import ValidationError

    from common.file_validators import sanitize_pdf_file, validate_antivirus
    from security.audit_service import AuditService

    try:
        model = apps.get_model(app_label, model_name)
        instance = model.objects.get(pk=object_id)
        file_field = getattr(instance, file_field_name, None)

        if not file_field or not file_field.name:
            logger.warning(f"[AsyncScan] No file attached to {app_label}.{model_name} #{object_id}")
            return "No file to scan"

        # 1. Perform PDF sanitization if it's a PDF
        if file_field.name.lower().endswith(".pdf"):
            try:
                sanitized = sanitize_pdf_file(file_field)
                if sanitized:
                    instance.save(update_fields=[file_field_name])
                    logger.info(f"[AsyncScan] Sanitized PDF for {app_label}.{model_name} #{object_id}")
            except Exception as exc:
                logger.error(f"[AsyncScan] PDF sanitization failed for {object_id}: {exc}")

        # 2. Perform ClamAV antivirus scanning
        try:
            validate_antivirus(file_field)
            logger.info(f"[AsyncScan] Antivirus scan clean for {app_label}.{model_name} #{object_id}")
        except ValidationError as val_err:
            logger.critical(f"[AsyncScan] SECURITY ALERT: File failed antivirus scan on {app_label}.{model_name} #{object_id}: {val_err}")

            file_name = file_field.name
            file_field.delete(save=False)

            if hasattr(instance, "description"):
                instance.description = f"[QUARANTINED] Infected file '{file_name}' removed by security scanner."
                instance.save(update_fields=["description", file_field_name])
            else:
                instance.save(update_fields=[file_field_name])

            user = getattr(instance, "user", None) or getattr(instance, "client", None)
            if user:
                from community.models import Notification
                Notification.objects.create(
                    recipient=user,
                    title="Security Alert: File Quarantined",
                    message=f"Your uploaded file '{file_name}' failed antivirus verification and was removed.",
                )

            AuditService.log_action(
                action="security_event",
                resource_type=f"{app_label}.{model_name}",
                resource_id=str(object_id),
                details={
                    "event_type": "file_quarantined",
                    "description": f"Infected file '{file_name}' stripped from {app_label}.{model_name} #{object_id}",
                    "severity": "critical",
                    "ip_address": "127.0.0.1",
                },
                level="critical",
                user=user,
            )
            return f"Quarantined infected file: {val_err}"

        # 3. If clean and follow-up task provided, dispatch it
        if follow_up_task:
            from importlib import import_module
            module_name, task_name = follow_up_task.rsplit(".", 1)
            task_func = getattr(import_module(module_name), task_name)
            task_func.delay(object_id)

        return "Scan clean"

    except Exception as exc:
        logger.error(f"[AsyncScan] Task error on {app_label}.{model_name} #{object_id}: {exc}")
        raise self.retry(exc=exc) from exc
