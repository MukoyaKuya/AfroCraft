import os
import subprocess
import sys
from unittest.mock import patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase, override_settings

from config.startup_checks import validate_production_environment

BASE_PROD_SETTINGS = {
    "DEBUG": False,
    "SECRET_KEY": "x" * 64,
    "PLATFORM_URL": "https://ujuzi.space",
    "PLATFORM_EMAIL": "support@ujuzi.space",
    "ALLOWED_HOSTS": ["ujuzi.com"],
    "CSRF_TRUSTED_ORIGINS": ["https://ujuzi.com"],
    "ACCOUNT_EMAIL_VERIFICATION": "mandatory",
    "SECURE_SSL_REDIRECT": True,
    "SESSION_COOKIE_SECURE": True,
    "CSRF_COOKIE_SECURE": True,
    "ENABLE_PROFILING": False,
    "MIDDLEWARE": [],
    "CACHES": {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": "redis://localhost:6379/1",
        }
    },
    "CSP_SCRIPT_SRC": ("'self'", "https://meet.jit.si", "https://8x8.vc"),
    "CSP_STYLE_SRC": ("'self'",),
    "CSP_FONT_SRC": ("'self'",),
    "MPESA_ENVIRONMENT": "production",
    "MPESA_SHORTCODE": "123456",
    "MPESA_CALLBACK_URL": "https://ujuzi.com/mpesa/callback/",
    "GS_BUCKET_NAME": "ujuzi-media",
    "CLAMAV_HOST": "clamav",
    "CLAMAV_PORT": 3310,
    "CLAMAV_FAIL_CLOSED": True,
    "SENTRY_TRACES_SAMPLE_RATE": 0.1,
}


class ProductionSecurityConfigTests(TestCase):
    def _required_env(self):
        return {
            "PLATFORM_URL": "https://ujuzi.space",
            "PLATFORM_EMAIL": "support@ujuzi.space",
            "MPESA_ENVIRONMENT": "production",
            "MPESA_CONSUMER_KEY": "test-key",
            "MPESA_CONSUMER_SECRET": "test-secret",
            "MPESA_PASSKEY": "test-passkey",
            "MPESA_SHORTCODE": "123456",
            "MPESA_CALLBACK_URL": "https://ujuzi.com/mpesa/callback/",
            "EMAIL_HOST_USER": "ops@ujuzi.com",
            "EMAIL_HOST_PASSWORD": "email-password",
            "REDIS_URL": "redis://localhost:6379/1",
            "GS_BUCKET_NAME": "ujuzi-media",
            "SENTRY_DSN": "https://public@example.com/1",
        }

    def test_prod_settings_refuses_debug_true_in_isolated_process(self):
        env = os.environ.copy()
        env["DEBUG"] = "True"

        result = subprocess.run(
            [sys.executable, "-c", "import config.settings.prod"],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("config.settings.prod refuses DEBUG=True", result.stdout + result.stderr)

    @override_settings(**BASE_PROD_SETTINGS)
    def test_rejects_wildcard_csrf_origin_in_production(self):
        with (
            patch.dict("os.environ", self._required_env(), clear=False),
            self.settings(CSRF_TRUSTED_ORIGINS=["https://*.run.app"]),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_requires_mandatory_email_verification_in_production(self):
        with (
            patch.dict("os.environ", self._required_env(), clear=False),
            self.settings(ACCOUNT_EMAIL_VERIFICATION="none"),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_rejects_silk_in_production(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            ENABLE_PROFILING=True,
            MIDDLEWARE=["silk.middleware.SilkyMiddleware"],
        ), self.assertRaises(ImproperlyConfigured):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_rejects_non_shared_production_cache(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            CACHES={
                "default": {
                    "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                    "LOCATION": "ujuzi-cache",
                }
            }
        ), self.assertRaises(ImproperlyConfigured):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_requires_secret_key_in_production(self):
        with (
            patch.dict("os.environ", self._required_env(), clear=False),
            self.settings(SECRET_KEY=""),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_requires_live_mpesa_configuration_in_production(self):
        env = self._required_env()
        env["MPESA_ENVIRONMENT"] = "sandbox"
        env["MPESA_SHORTCODE"] = "174379"
        with (
            patch.dict("os.environ", env, clear=False),
            self.settings(MPESA_ENVIRONMENT="sandbox", MPESA_SHORTCODE="174379"),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_requires_enterprise_observability_email_and_media_env(self):
        env = self._required_env()
        env.pop("SENTRY_DSN")
        env.pop("EMAIL_HOST_PASSWORD")
        env.pop("GS_BUCKET_NAME")
        with (
            patch.dict("os.environ", env, clear=True),
            self.settings(GS_BUCKET_NAME=""),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_requires_fail_closed_antivirus_scanning_in_production(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            CLAMAV_FAIL_CLOSED=False,
        ), self.assertRaises(ImproperlyConfigured):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_rejects_invalid_sentry_trace_sample_rate(self):
        with (
            patch.dict("os.environ", self._required_env(), clear=False),
            self.settings(SENTRY_TRACES_SAMPLE_RATE=1.5),
            self.assertRaises(ImproperlyConfigured),
        ):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_warns_on_dev_cdn_script_sources_in_production(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            CSP_SCRIPT_SRC=BASE_PROD_SETTINGS["CSP_SCRIPT_SRC"] + ("https://cdn.tailwindcss.com",)
        ), self.assertLogs("config.startup_checks", level="WARNING") as logs:
            validate_production_environment()
        self.assertTrue(any("cdn.tailwindcss.com" in message for message in logs.output))

    @override_settings(**BASE_PROD_SETTINGS)
    def test_warns_on_dev_cdn_style_and_font_sources_in_production(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            CSP_STYLE_SRC=BASE_PROD_SETTINGS["CSP_STYLE_SRC"] + ("https://fonts.googleapis.com",),
            CSP_FONT_SRC=BASE_PROD_SETTINGS["CSP_FONT_SRC"] + ("https://fonts.gstatic.com",),
        ), self.assertLogs("config.startup_checks", level="WARNING") as logs:
            validate_production_environment()

        self.assertTrue(any("fonts.googleapis.com" in message for message in logs.output))
        self.assertTrue(any("fonts.gstatic.com" in message for message in logs.output))

    @override_settings(**BASE_PROD_SETTINGS)
    def test_warns_when_frontend_bundle_is_not_marked_ready(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            ALLOW_EXTERNAL_FRONTEND_CDN=False,
            FRONTEND_ASSET_BUNDLE_READY=False,
        ), self.assertLogs("config.startup_checks", level="WARNING") as logs:
            validate_production_environment()

        self.assertTrue(any("no local frontend asset bundle" in message for message in logs.output))

    @override_settings(**BASE_PROD_SETTINGS)
    def test_rejects_ready_frontend_bundle_with_missing_required_assets(self):
        with patch.dict("os.environ", self._required_env(), clear=False), self.settings(
            FRONTEND_ASSET_BUNDLE_READY=True,
            FRONTEND_REQUIRED_STATIC_ASSETS={
                "tailwind": ("vendor/tailwind/tailwind.min.css",),
            },
        ), patch("django.contrib.staticfiles.finders.find", return_value=None), self.assertRaises(ImproperlyConfigured):
            validate_production_environment()

    @override_settings(**BASE_PROD_SETTINGS)
    def test_accepts_ready_frontend_bundle_when_required_assets_exist(self):
        with (
            patch.dict("os.environ", self._required_env(), clear=False),
            self.settings(
                FRONTEND_ASSET_BUNDLE_READY=True,
                FRONTEND_REQUIRED_STATIC_ASSETS={
                    "tailwind": ("vendor/tailwind/tailwind.min.css",),
                },
            ),
            patch("django.contrib.staticfiles.finders.find", return_value="static/vendor/tailwind/tailwind.min.css"),
        ):
            validate_production_environment()

