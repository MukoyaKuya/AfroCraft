import logging

from django.conf import settings
from django.core.cache import cache
from django.db import connections
from django.http import JsonResponse
from django.utils.text import slugify

logger = logging.getLogger(__name__)


def health_check_view(request):
    return JsonResponse({
        "status": "ok",
        "service": slugify(settings.PLATFORM_NAME),
        "request_id": getattr(request, "request_id", None),
    })


def readiness_check_view(request):
    health_status = {
        "status": "healthy",
        "request_id": getattr(request, "request_id", None),
        "services": {
            "database": "unknown",
            "cache": "unknown",
        },
    }

    try:
        db_conn = connections['default']
        db_conn.cursor()
        health_status["services"]["database"] = "ok"
    except Exception as exc:
        logger.error(f"Readiness Check: Database unreachable: {exc}")
        health_status["services"]["database"] = "down"
        health_status["status"] = "unhealthy"

    try:
        cache.set("health_check_ping", "pong", timeout=5)
        if cache.get("health_check_ping") == "pong":
            health_status["services"]["cache"] = "ok"
        else:
            health_status["services"]["cache"] = "degraded"
            health_status["status"] = "degraded"
    except Exception as exc:
        logger.error(f"Readiness Check: Cache unreachable: {exc}")
        health_status["services"]["cache"] = "down"
        health_status["status"] = "degraded"

    try:
        from celery import current_app

        inspect = current_app.control.inspect(timeout=0.5)
        if inspect.stats():
            health_status["services"]["celery"] = "ok"
        else:
            health_status["services"]["celery"] = "no_workers"
            if health_status["status"] == "healthy":
                health_status["status"] = "degraded"
    except Exception as exc:
        logger.warning(f"Readiness Check: Celery check failed: {exc}")
        health_status["services"]["celery"] = "unknown"

    status_code = 200 if health_status["status"] == "healthy" else 503
    return JsonResponse(health_status, status=status_code)
