from django.apps import AppConfig

DOMAIN_TASK_MODULES = (
    'admin_portal.tasks',
    'ai_assistant.tasks',
    'bookings.tasks',
    'community.tasks',
    'documents.tasks',
    'payments.tasks',
    'marketplace.tasks',
    'profiles.tasks',
    'retainers.tasks',
    'security.tasks',
)


class SitewideConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'sitewide'

    def ready(self):
        import logging
        from importlib import import_module

        logger = logging.getLogger(__name__)

        for task_module in DOMAIN_TASK_MODULES:
            try:
                import_module(task_module)
            except Exception:
                logger.exception(
                    "Celery task import failed during AppConfig.ready(): %s",
                    task_module,
                )
                raise

        from config.startup_checks import validate_production_environment

        validate_production_environment()
