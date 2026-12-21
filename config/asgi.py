"""
ASGI config for Ujuzi.Space — Django Channels (HTTP + WebSocket).

Routes:
  HTTP  → Django ASGI application (standard views)
  WS    → Django Channels consumers (chat, notifications)
"""
import os

from django.core.exceptions import ImproperlyConfigured

settings_module = os.environ.get('DJANGO_SETTINGS_MODULE')
valid_settings = {'config.settings.dev', 'config.settings.test', 'config.settings.prod'}
if not settings_module or settings_module not in valid_settings:
    raise ImproperlyConfigured(
        f"DJANGO_SETTINGS_MODULE must be explicitly set to one of {sorted(list(valid_settings))}.\n"
        f"Currently got: {settings_module!r}.\n"
        "To resolve, set the environment variable prior to execution."
    )

from channels.auth import AuthMiddlewareStack  # noqa: E402
from channels.routing import ProtocolTypeRouter, URLRouter  # noqa: E402
from channels.security.websocket import AllowedHostsOriginValidator  # noqa: E402
from django.core.asgi import get_asgi_application  # noqa: E402

# Initialize Django first (required before importing models/consumers)
django_asgi_app = get_asgi_application()

from config.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter({
    # Standard HTTP requests → Django views (unchanged)
    'http': django_asgi_app,

    # WebSocket → Channels consumers
    # AllowedHostsOriginValidator enforces ALLOWED_HOSTS for WS connections
    # AuthMiddlewareStack provides request.user from session cookie
    'websocket': AllowedHostsOriginValidator(
        AuthMiddlewareStack(
            URLRouter(websocket_urlpatterns)
        )
    ),
})
