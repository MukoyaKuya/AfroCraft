import logging
import re
import uuid

from allauth.mfa.utils import is_mfa_enabled
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.shortcuts import redirect

from common.client_ip import get_client_ip
from security.abuse import (
    abuse_exempt_path,
    abuse_throttle_enabled,
    hard_limit,
    record_request_burst,
    soft_limit,
    temp_block_ip,
    too_many_requests_response,
)

security_logger = logging.getLogger('security')

# Maximum length for any single user-controlled value written into a log line.
_LOG_VALUE_MAX_LEN = 200
# Control characters that break structured log parsers or enable log injection.
_LOG_CTRL_RE = re.compile(r'[\r\n\t\x00-\x1f\x7f]')


def _sanitize_log_value(value: object) -> str:
    """Strip control characters from a user-supplied value before logging.

    Prevents log injection attacks where a crafted username, path, or IP
    containing newlines could forge additional log entries or corrupt
    structured (JSON/CEF) log parsers.
    """
    sanitized = _LOG_CTRL_RE.sub('', str(value))
    return sanitized[:_LOG_VALUE_MAX_LEN]


class RequestIDMiddleware:
    """
    Attach a stable request ID to each request/response for log correlation.
    """

    HEADER_NAME = 'HTTP_X_REQUEST_ID'
    RESPONSE_HEADER = 'X-Request-ID'
    MAX_LENGTH = 128

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request_id = self._get_or_create_request_id(request)
        request.request_id = request_id

        response = self.get_response(request)
        response[self.RESPONSE_HEADER] = request_id
        return response

    def _get_or_create_request_id(self, request):
        incoming = (request.META.get(self.HEADER_NAME) or '').strip()
        if incoming and self._is_valid_request_id(incoming):
            return incoming[:self.MAX_LENGTH]
        return uuid.uuid4().hex

    def _is_valid_request_id(self, value):
        return all(char.isalnum() or char in {'-', '_', '.'} for char in value[:self.MAX_LENGTH])


class StaffMFAMiddleware:
    """
    Require MFA enrollment before authenticated staff/admins enter privileged UI.
    """

    PROTECTED_PREFIXES = ("/admin/", "/portal/admin/")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if self._requires_mfa_redirect(request):
            messages.error(
                request,
                "Two-factor authentication is required before accessing staff or admin tools.",
            )
            return redirect("mfa_index")

        return self.get_response(request)

    def _requires_mfa_redirect(self, request):
        if not getattr(settings, "STAFF_MFA_REQUIRED", not settings.DEBUG):
            return False
        if not request.path.startswith(self.PROTECTED_PREFIXES):
            return False
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return False
        if not (user.is_staff or user.is_superuser):
            return False
        return not is_mfa_enabled(user)


class AbuseThrottleMiddleware:
    """
    Soft global burst control: 429 on soft limit, temporary BlockedIP on hard limit.

    Runs after IPBlockMiddleware. Disabled in DEBUG by default. Exempts static,
    media, health, and payment webhooks so legitimate bursts are not blocked.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not abuse_throttle_enabled() or abuse_exempt_path(request.path):
            return self.get_response(request)

        ip = get_client_ip(request)
        count = record_request_burst(ip)
        if count <= 0:
            return self.get_response(request)

        if count > hard_limit():
            temp_block_ip(
                ip,
                reason=f"Auto-block: {count} requests in {getattr(settings, 'ABUSE_WINDOW_SECONDS', 10)}s",
            )
            return too_many_requests_response()

        if count > soft_limit():
            security_logger.warning(
                "Soft rate limit | IP: %s | Path: %s | Count: %s",
                _sanitize_log_value(ip),
                _sanitize_log_value(request.path),
                count,
            )
            return too_many_requests_response()

        return self.get_response(request)


class SecurityEventMiddleware:
    """
    Logs security-relevant events for monitoring and audit trails.
    """

    # Paths that indicate authentication attempts
    AUTH_PATHS = [
        '/client/login/',
        '/creator/login/',
        '/admin/login/',
    ]

    # Paths that require special monitoring
    SENSITIVE_PATHS = [
        '/admin/',
        '/portal/admin/',
        '/webhooks/mpesa/appointment/',
        '/webhooks/mpesa/sponsorship/',
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # Log security events based on response status and path
        self._log_security_events(request, response)

        return response

    def _log_security_events(self, request, response):
        """
        Log security-relevant events based on request and response.
        """
        path = request.path
        method = request.method
        status_code = response.status_code
        ip = get_client_ip(request)
        user = request.user.username if request.user.is_authenticated else 'anonymous'
        request_id = getattr(request, 'request_id', '-')

        # Sanitize all user-controlled values before they reach log lines (CWE-117).
        safe_rid = _sanitize_log_value(request_id)
        safe_path = _sanitize_log_value(path)
        safe_user = _sanitize_log_value(user)
        safe_ip = _sanitize_log_value(ip)

        # 1. Log failed login attempts (POST to login with non-success response)
        if method == 'POST' and path in self.AUTH_PATHS and status_code != 302:
            safe_username = _sanitize_log_value(request.POST.get('username', 'unknown'))
            security_logger.warning(
                "Failed login attempt | RequestID: %s | Path: %s | Username: %s | IP: %s",
                safe_rid, safe_path, safe_username, safe_ip,
            )

        # 2. Log 403 Forbidden responses (authorization failures)
        if status_code == 403:
            security_logger.warning(
                "Authorization denied | RequestID: %s | User: %s | Path: %s | Method: %s | IP: %s",
                safe_rid, safe_user, safe_path, method, safe_ip,
            )

        # 3. Log 401 Unauthorized responses
        if status_code == 401:
            security_logger.warning(
                "Unauthorized access attempt | RequestID: %s | User: %s | Path: %s | IP: %s",
                safe_rid, safe_user, safe_path, safe_ip,
            )

        # 4. Log admin access
        if path.startswith('/admin/') and request.user.is_authenticated and (
            request.user.is_staff or request.user.is_superuser
        ):
            security_logger.info(
                "Admin access | RequestID: %s | User: %s | Path: %s | IP: %s",
                safe_rid, safe_user, safe_path, safe_ip,
            )

        # 5. Log payment callback access
        if path in ['/webhooks/mpesa/appointment/', '/webhooks/mpesa/sponsorship/']:
            security_logger.info(
                "Payment callback received | RequestID: %s | Path: %s | IP: %s | Status: %s",
                safe_rid, safe_path, safe_ip, status_code,
            )

        # 6. Log 5xx errors (potential security issues)
        if 500 <= status_code < 600:
            security_logger.error(
                "Server error | RequestID: %s | Path: %s | User: %s | IP: %s | Status: %s",
                safe_rid, safe_path, safe_user, safe_ip, status_code,
            )


class IPBlockMiddleware:
    """
    Block requests from blacklisted IP addresses.
    Checks database for blocked IPs before processing requests.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ip = get_client_ip(request)
        if self._is_ip_blocked(ip):
            security_logger.warning(
                "Blocked IP access attempt | IP: %s | Path: %s",
                _sanitize_log_value(ip),
                _sanitize_log_value(request.path),
            )
            from django.http import HttpResponseForbidden
            return HttpResponseForbidden(
                "<h1>Access Denied</h1>"
                "<p>Your IP address has been blocked due to suspicious activity.</p>"
                "<p>If you believe this is an error, please contact support.</p>"
            )

        return self.get_response(request)

    def _is_ip_blocked(self, ip):
        """Check if IP is currently blocked (cached).

        Uses a single DB query (``first()``) to retrieve the block record and
        evaluate ``is_currently_blocked``, avoiding the previous pattern of a
        separate ``exists()`` followed by ``get()`` (two round-trips per cold entry).
        """
        from security.models import BlockedIP

        cache_key = f'ip_blocked_{ip}'
        is_blocked = cache.get(cache_key)

        if is_blocked is not None:
            return is_blocked

        try:
            # Single query: fetch the active block record (if any) and evaluate it.
            block = BlockedIP.objects.filter(ip_address=ip, is_active=True).first()
            result = block.is_currently_blocked if block is not None else False
            cache.set(cache_key, result, 300)
            return result

        except Exception as exc:
            security_logger.error("IP block check failed: %s", exc)
            return False
