import logging
import re

from common.client_ip import get_client_ip

logger = logging.getLogger(__name__)

# Compile regex patterns for known legacy API paths
LEGACY_PATHS = [
    r"^/api/auth/",
    r"^/api/creators/",
    r"^/api/bookings/",
    r"^/api/jobs/",
    r"^/api/messages/",
    r"^/api/community/",
    r"^/api/ai/",
    r"^/api/audit/",
    r"^/api/notifications/",
    r"^/api/openapi.json",
    r"^/api/docs",
]
LEGACY_REGEXES = [re.compile(pattern) for pattern in LEGACY_PATHS]


class APIDeprecationMiddleware:
    """
    Middleware to intercept, log, and dynamically rewrite legacy unversioned
    API paths (/api/...) to versioned API paths (/api/v1/...).

    Only rewrites known legacy API endpoints to avoid hiding bad clients
    or generating confusing routing states for unknown routes.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path_info

        # Intercept legacy /api/ requests that are not versioned /api/v1/
        if path.startswith("/api/") and not path.startswith("/api/v1/"):
            is_known_legacy = any(pattern.match(path) for pattern in LEGACY_REGEXES)
            
            # Extract IP address for audit logs
            ip = get_client_ip(request)

            if is_known_legacy:
                # Log deprecation warning
                logger.warning(
                    "DEPRECATION WARNING: Accessing legacy API path '%s' from IP '%s'. "
                    "Client should be updated to use versioned API prefix '/api/v1/'.",
                    path,
                    ip,
                )
                # Rewrite path to versioned prefix
                rewritten_path = path.replace("/api/", "/api/v1/", 1)
                request.path_info = rewritten_path
                request.path = rewritten_path
            else:
                # Log unknown /api/ requests to expose invalid routes/clients
                logger.warning(
                    "UNKNOWN API URL: Accessing unknown API path '%s' from IP '%s'. "
                    "Allowing request to return 404.",
                    path,
                    ip,
                )

        response = self.get_response(request)
        return response
