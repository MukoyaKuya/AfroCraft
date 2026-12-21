"""Automated test settings for Ujuzi.Space."""

import os

os.environ.setdefault("DEBUG", "True")
os.environ.setdefault("SECRET_KEY", "ujuzi-test-secret-key-not-for-production")
os.environ.setdefault("ALLOWED_HOSTS", "localhost,127.0.0.1,testserver")
os.environ.setdefault("CLAMAV_FAIL_CLOSED", "False")
os.environ.setdefault("MPESA_MOCK_ENABLED", "True")

from .base import *  # noqa: E402,F403

# Remove daphne during testing to avoid autobahn/twisted import issues.
# ASGI is not needed for test runs; Channels can use in-memory layer.
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "daphne"]  # noqa: F405

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
TESTING = True
RATELIMIT_ENABLE = False
ABUSE_THROTTLE_ENABLED = False
WS_CONNECTION_CAP_ENABLED = False
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
REALTIME_LOG_FAILURES = False

# Fallback to local memory cache and DB sessions when Redis is not configured/running for tests
if not os.getenv("REDIS_TEST"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
    SESSION_ENGINE = "django.contrib.sessions.backends.db"

# Fallback to SQLite when Postgres test environment is not explicitly enabled
if not os.getenv("POSTGRES_TEST") and not os.getenv("DATABASE_URL_DIRECT"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "test_db.sqlite3",  # noqa: F405
        }
    }

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
