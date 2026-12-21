"""Production settings overlay for Ujuzi.Space."""

import os

from django.core.exceptions import ImproperlyConfigured

TRUTHY_ENV_VALUES = {"1", "true", "yes", "on"}

if os.environ.get("DEBUG", "False").strip().lower() in TRUTHY_ENV_VALUES:
    raise ImproperlyConfigured(
        "config.settings.prod refuses DEBUG=True. "
        "Unset DEBUG or set DEBUG=False before loading production settings."
    )

os.environ["DEBUG"] = "False"
os.environ.setdefault("CLAMAV_FAIL_CLOSED", "True")

from .base import *  # noqa: E402,F403

# Force CONN_MAX_AGE to 0 in production when PgBouncer transaction pooling is active
if "default" in DATABASES:  # noqa: F405
    DATABASES["default"]["CONN_MAX_AGE"] = 0  # noqa: F405

# Security hardening for production (ensures manage.py check --deploy passes with zero warnings)
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000  # 1 year
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"

# JWT blacklist / session cache must be shared across workers (not LocMem).
_cache_backend = CACHES["default"]["BACKEND"]  # noqa: F405
if "locmem" in _cache_backend.lower():
    raise ImproperlyConfigured(
        "Production requires a shared cache (Redis) for JWT token blacklisting "
        "across workers. Set REDIS_URL or CACHE_BACKEND="
        "django.core.cache.backends.redis.RedisCache."
    )

