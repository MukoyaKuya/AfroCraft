"""Local development settings for Ujuzi.Space."""

import os

os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("SECRET_KEY", "ujuzi-dev-secret-key-not-for-production-change-me")
os.environ.setdefault("ALLOWED_HOSTS", "localhost,127.0.0.1,[::1]")
os.environ.setdefault("CLAMAV_FAIL_CLOSED", "False")
os.environ.setdefault("MPESA_MOCK_ENABLED", "True")

from .base import *  # noqa: E402,F403

# A developer shell may inherit REDIS_URL from Celery/cache configuration even
# when its local Redis service is stopped. Keep Channels self-contained for
# runserver; opt into Redis explicitly when testing cross-process WebSockets.
if os.getenv("DEV_USE_REDIS_CHANNELS", "false").strip().lower() not in {"1", "true", "yes", "on"}:
    CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        },
    }

EMAIL_BACKEND = os.getenv("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
ACCOUNT_EMAIL_VERIFICATION = os.getenv("ACCOUNT_EMAIL_VERIFICATION", "none")
RATELIMIT_ENABLE = False
