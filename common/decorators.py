import logging
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django_ratelimit.decorators import ratelimit
from django_ratelimit.exceptions import Ratelimited

logger = logging.getLogger(__name__)


def safe_ratelimit(key, rate, method='POST'):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if settings.DEBUG:
                return fn(request, *args, **kwargs)

            limited_fn = ratelimit(key=key, rate=rate, method=method)(fn)
            try:
                return limited_fn(request, *args, **kwargs)
            except Ratelimited:
                logger.warning(f"Rate limit exceeded: {request.path} from {request.META.get('REMOTE_ADDR')}")
                messages.error(
                    request,
                    "Too many attempts. Please try again in a few minutes.",
                )
                return redirect('home')

        return wrapped
    return decorator


def check_honeypot(field_name='website'):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if request.method == 'POST':
                honeypot_value = request.POST.get(field_name, '').strip()
                if honeypot_value:
                    logger.warning(
                        f"Honeypot triggered: {request.path} | "
                        f"IP: {request.META.get('REMOTE_ADDR')} | "
                        f"User: {request.user.username if request.user.is_authenticated else 'anonymous'}"
                    )
                    return redirect('home')

            return fn(request, *args, **kwargs)

        return wrapped
    return decorator


def require_email_verified(fn):
    @wraps(fn)
    def wrapped(request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_email_verified:
            messages.warning(
                request,
                "Please verify your email address before accessing this feature.",
            )
            return redirect('resend_verification')

        return fn(request, *args, **kwargs)

    return wrapped


def check_spam_content(content_field='content'):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if request.method == 'POST':
                from security.spam_detector import calculate_spam_score

                content = request.POST.get(content_field, '')
                spam_score = calculate_spam_score(content)

                if spam_score >= 60:
                    logger.warning(
                        f"Spam content detected: {request.path} | "
                        f"Score: {spam_score} | "
                        f"User: {request.user.username if request.user.is_authenticated else 'anonymous'}"
                    )
                    messages.error(
                        request,
                        "Your submission appears to contain spam or inappropriate content. "
                        "Please revise and try again.",
                    )
                    return redirect(request.META.get('HTTP_REFERER', 'home'))

            return fn(request, *args, **kwargs)

        return wrapped
    return decorator


def check_duplicate_content(content_field='content'):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if request.method == 'POST' and request.user.is_authenticated:
                from security.spam_detector import is_duplicate_content

                content = request.POST.get(content_field, '')
                if is_duplicate_content(content, user_id=request.user.id):
                    logger.warning(
                        f"Duplicate content detected: {request.path} | "
                        f"User: {request.user.username}"
                    )
                    messages.error(
                        request,
                        "You've already posted this content recently. "
                        "Please wait before posting duplicate content.",
                    )
                    return redirect(request.META.get('HTTP_REFERER', 'home'))

            return fn(request, *args, **kwargs)

        return wrapped
    return decorator


def check_trust_level(minimum_level=1):
    def decorator(fn):
        @wraps(fn)
        def wrapped(request, *args, **kwargs):
            if request.user.is_authenticated:
                from security.spam_detector import get_user_trust_level

                user_level = get_user_trust_level(request.user)

                if user_level < minimum_level:
                    level_names = ['new', 'verified', 'active', 'trusted']
                    required_name = level_names[minimum_level]

                    messages.warning(
                        request,
                        f"This feature requires {required_name} user status. "
                        f"Please complete more activities to unlock this feature.",
                    )
                    return redirect('home')

            return fn(request, *args, **kwargs)

        return wrapped
    return decorator
