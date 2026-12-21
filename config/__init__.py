# This will make sure the Celery app is always imported when
# Django starts so that shared_task will use this app.
# Only import if Celery is needed (has Redis configured)
try:
    from .celery import app as celery_app
    __all__ = ('celery_app',)
except Exception:
    # Celery not configured or Redis not available, skip background tasks
    __all__ = ()