"""
Run Django's production deployment check with production-like env vars.
Usage: python tools/run_production_check.py
"""

import os
import sys

# Set production-like environment variables BEFORE importing Django
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.prod"
os.environ["DEBUG"] = "False"
os.environ["SECRET_KEY"] = (
    "production-security-test-key-that-is-at-least-sixty-four"
    "-characters-long-1234567890abcdef"
)
os.environ["ALLOWED_HOSTS"] = "example.com"
os.environ["CSRF_TRUSTED_ORIGINS"] = "https://example.com"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["MPESA_ENVIRONMENT"] = "production"
os.environ["MPESA_CONSUMER_KEY"] = "test"
os.environ["MPESA_CONSUMER_SECRET"] = "test"
os.environ["MPESA_PASSKEY"] = "test"
os.environ["MPESA_SHORTCODE"] = "123456"
os.environ["MPESA_CALLBACK_URL"] = "https://example.com/payments/callback/"
os.environ["MPESA_CALLBACK_SECRET"] = "test-callback-secret"
os.environ["EMAIL_HOST_USER"] = "ops@example.com"
os.environ["EMAIL_HOST_PASSWORD"] = "test-email-secret"
os.environ["SENTRY_DSN"] = "https://public@example.com/1"
os.environ["GS_BUCKET_NAME"] = "ujuzi-prod-media"
os.environ["ACCOUNT_EMAIL_VERIFICATION"] = "mandatory"
os.environ["RATELIMIT_ENABLE"] = "True"
os.environ["CACHE_BACKEND"] = "django.core.cache.backends.redis.RedisCache"
os.environ["CACHE_LOCATION"] = "redis://localhost:6379/1"
os.environ["GS_PUBLIC_MEDIA"] = "False"
os.environ["GS_QUERYSTRING_AUTH"] = "True"
os.environ["FRONTEND_ASSET_BUNDLE_READY"] = "True"
os.environ["ALLOW_EXTERNAL_FRONTEND_CDN"] = "False"
os.environ["CLAMAV_HOST"] = "clamav"
os.environ["CLAMAV_PORT"] = "3310"
os.environ["CLAMAV_FAIL_CLOSED"] = "True"
os.environ["MPESA_REQUEST_TIMEOUT"] = "15.0"
os.environ["SENTRY_ENVIRONMENT"] = "production"
os.environ["SENTRY_RELEASE"] = "v1.0.0-test"

# Ensure project root is in sys.path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def main():
    import django
    from django.core.management import execute_from_command_line

    django.setup()
    sys.argv = ["manage.py", "check", "--deploy", "--fail-level", "ERROR"]
    execute_from_command_line()


if __name__ == "__main__":
    main()
