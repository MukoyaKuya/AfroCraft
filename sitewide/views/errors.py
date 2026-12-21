import logging

from django.shortcuts import render

logger = logging.getLogger(__name__)


def _get_request_id(request):
    return getattr(request, "request_id", None)


def handler403(request, exception=None):
    from django_ratelimit.exceptions import Ratelimited

    if isinstance(exception, Ratelimited):
        return ratelimit_error_view(request, exception)

    request_id = _get_request_id(request)
    logger.warning(
        "403 Forbidden | path=%s | user=%s | request_id=%s",
        request.path,
        request.user.username if request.user.is_authenticated else "anonymous",
        request_id,
    )
    return render(request, '403.html', {
        'error_code': '403',
        'error_title': 'Access Denied',
        'error_message': "You don't have permission to access this page. This might be because your session expired or you don't have the required role.",
        'request_id': request_id,
    }, status=403)


def handler404(request, exception):
    request_id = _get_request_id(request)
    logger.warning(
        "404 Not Found | path=%s | referrer=%s | request_id=%s",
        request.path,
        request.META.get("HTTP_REFERER", "-"),
        request_id,
    )
    return render(request, '404.html', {
        'error_code': '404',
        'error_title': 'Page Not Found',
        'error_message': "The page you're looking for doesn't exist or has been moved.",
        'request_id': request_id,
    }, status=404)


def handler500(request):
    request_id = _get_request_id(request)
    logger.error(
        "500 Internal Server Error | path=%s | user=%s | request_id=%s",
        request.path,
        request.user.username if request.user.is_authenticated else "anonymous",
        request_id,
    )
    return render(request, '500.html', {
        'error_code': '500',
        'error_title': 'Unexpected Error',
        'error_message': "We encountered an unexpected error on our end. Our technical team has been notified and is looking into it.",
        'request_id': request_id,
    }, status=500)


def csrf_failure(request, reason=""):
    request_id = _get_request_id(request)
    logger.warning(
        "CSRF Failure | path=%s | user=%s | request_id=%s | reason=%s",
        request.path,
        request.user.username if request.user.is_authenticated else "anonymous",
        request_id,
        reason or "-",
    )
    return render(request, '403.html', {
        'error_title': 'Security Verification Failed',
        'error_message': 'Your security token (CSRF) could not be verified. This usually happens if you stay on a page too long or have cookies disabled.',
        'reason': reason,
        'request_id': request_id,
    }, status=403)


def ratelimit_error_view(request, exception=None):
    request_id = _get_request_id(request)
    logger.warning(
        "429 Rate Limited | path=%s | user=%s | request_id=%s",
        request.path,
        request.user.username if request.user.is_authenticated else "anonymous",
        request_id,
    )
    return render(request, '403.html', {
        'error_code': '429',
        'error_title': 'Too Many Requests',
        'error_message': "You've made too many requests in a short period. Please wait a moment and try again.",
        'request_id': request_id,
    }, status=429)
