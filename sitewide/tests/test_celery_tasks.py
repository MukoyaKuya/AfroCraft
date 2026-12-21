"""
Smoke tests for Celery task registration.

Verifies that every ``@shared_task``-decorated function resolves to a
registered task name in the Celery app registry.  This catches typos,
missing imports, import cycles that prevent autodiscovery, and orphaned
beat-schedule entries.

Usage::

    ./manage.py test sitewide.tests.test_celery_tasks --keepdb --verbosity 2
"""

from django.test import SimpleTestCase

from config.celery import app as celery_app

# ── Expected task inventory ────────────────────────────────────────────────
# Each entry is the fully-qualified dotted path that Celery's ``shared_task``
# derives from the function's ``__module__.__name__``.
# Keep this list synchronised with the actual ``@shared_task`` declarations.

EXPECTED_TASKS: frozenset[str] = frozenset({
    # ai_assistant
    "ai_assistant.tasks.generate_ai_response",

    # community
    "community.tasks.send_email_async",
    "community.tasks.send_notification_digest",

    # bookings
    "bookings.tasks.send_appointment_reminder",

    # admin_portal
    "admin_portal.tasks.generate_admin_report",

    # payments
    "payments.tasks.process_payment_callback",
    "payments.tasks.reconcile_pending_mpesa_payments",

    # documents
    "documents.tasks.process_vault_document",
    "documents.tasks.perform_document_review_task",
    "documents.tasks.cleanup_expired_document_reviews",

    # marketplace
    "marketplace.tasks.reconcile_pending_asset_purchases",

    # retainers
    "retainers.tasks.expire_retainer_subscriptions",

    # profiles
    "profiles.tasks.recalculate_creator_ratings",
    "profiles.tasks.expire_old_sponsorships",

    # security
    "security.tasks.cleanup_old_content_hashes",
    "security.tasks.scan_and_sanitize_file_async",

    # config (defined in celery.py itself)
    "config.celery.debug_task",
})

# Tasks referenced by the beat schedule (celery.py)
BEAT_TASK_NAMES: frozenset[str] = frozenset({
    "security.tasks.cleanup_old_content_hashes",
    "profiles.tasks.recalculate_creator_ratings",
    "profiles.tasks.expire_old_sponsorships",
    "community.tasks.send_notification_digest",
    "retainers.tasks.expire_retainer_subscriptions",
    "payments.tasks.reconcile_pending_mpesa_payments",
})

# Tasks referenced by task_routes (celery.py)
ROUTED_TASK_NAMES: frozenset[str] = frozenset({
    "community.tasks.send_email_async",
    "payments.tasks.process_payment_callback",
    "payments.tasks.reconcile_pending_mpesa_payments",
})


# ── Smoke tests ────────────────────────────────────────────────────────────


class TestCeleryTaskRegistration(SimpleTestCase):
    """Verify all tasks are correctly registered in the Celery app."""

    def test_all_expected_tasks_are_registered(self):
        """Every expected task name exists in the Celery app registry."""
        registered = set(celery_app.tasks.keys())
        missing = EXPECTED_TASKS - registered
        assert not missing, (
            f"{len(missing)} expected task(s) not found in Celery registry:\n"
            + "\n".join(f"  • {name}" for name in sorted(missing))
        )

    def test_no_extra_registered_tasks(self):
        """No unexpected task names are in the Celery registry (catches stale tasks)."""
        registered = set(celery_app.tasks.keys())
        # Exclude internal Celery framework tasks
        extra = {t for t in registered if not t.startswith("celery.")} - EXPECTED_TASKS
        assert not extra, (
            f"{len(extra)} unexpected task(s) in Celery registry (stale?):\n"
            + "\n".join(f"  • {name}" for name in sorted(extra))
        )

    def test_no_orphaned_beat_schedule_tasks(self):
        """Every beat-schedule task name resolves to a registered task."""
        for task_name in BEAT_TASK_NAMES:
            assert task_name in celery_app.tasks, (
                f"Beat-schedule task '{task_name}' is not registered. "
                "Check that the module is imported and autodiscovered."
            )

    def test_no_orphaned_routed_tasks(self):
        """Every task-routes entry resolves to a registered task."""
        for task_name in ROUTED_TASK_NAMES:
            assert task_name in celery_app.tasks, (
                f"task_routes entry '{task_name}' is not registered. "
                "Check that the module is imported and autodiscovered."
            )

    def test_every_expected_task_has_a_name(self):
        """Every registered task has a non-empty ``.name`` attribute.

        Uses ``.get()`` instead of ``[]`` because Celery's ``TaskRegistry``
        raises ``NotRegistered`` (not ``KeyError``) for missing keys.
        """
        for task_name in EXPECTED_TASKS:
            task = celery_app.tasks.get(task_name)
            assert task is not None, (
                f"Task '{task_name}' is not in the Celery registry"
            )
            assert task.name, f"Task '{task_name}' has an empty .name attribute"
            assert task.name == task_name, (
                f"Task .name ({task.name}) differs from expected key ({task_name})"
            )


class TestCeleryBeatScheduleIntegrity(SimpleTestCase):
    """Verify the beat schedule itself is internally consistent."""

    def test_beat_schedule_entries_have_required_keys(self):
        """Every beat-schedule entry has 'task' and 'schedule' keys."""
        for entry_name, entry in celery_app.conf.beat_schedule.items():
            assert "task" in entry, (
                f"Beat schedule entry '{entry_name}' missing 'task' key"
            )
            assert "schedule" in entry, (
                f"Beat schedule entry '{entry_name}' missing 'schedule' key"
            )

    def test_beat_schedule_tasks_resolve(self):
        """Every beat-schedule task name points at a registered task."""
        for entry_name, entry in celery_app.conf.beat_schedule.items():
            task_name = entry["task"]
            assert task_name in celery_app.tasks, (
                f"Beat schedule entry '{entry_name}' references "
                f"unknown task '{task_name}'"
            )


class TestCeleryTaskRoutesIntegrity(SimpleTestCase):
    """Verify task_routes entries reference real tasks."""

    def test_routed_tasks_resolve(self):
        """Every task_routes entry references a registered task."""
        for task_name in celery_app.conf.task_routes:
            if task_name == "*":
                continue  # catch-all pattern, not a real task name
            assert task_name in celery_app.tasks, (
                f"task_routes entry '{task_name}' is not a registered task"
            )
