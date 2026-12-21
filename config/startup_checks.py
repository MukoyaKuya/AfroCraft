"""
Production environment validation.
Ensures all critical security settings are configured correctly.
"""
import logging
import os
import sys

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

logger = logging.getLogger(__name__)


def _env_flag(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def iter_required_frontend_static_assets():
    configured_assets = getattr(settings, 'FRONTEND_REQUIRED_STATIC_ASSETS', {})
    if isinstance(configured_assets, dict):
        for group, paths in configured_assets.items():
            for path in paths:
                yield group, path
    else:
        for path in configured_assets:
            yield 'frontend', path


def find_missing_frontend_static_assets():
    from django.contrib.staticfiles import finders

    missing_assets = []
    for group, path in iter_required_frontend_static_assets():
        if not finders.find(path):
            missing_assets.append((group, path))
    return missing_assets


def validate_production_environment():
    """
    Validate that all required security settings are present in production.
    This runs at Django startup (via AppConfig.ready()).
    """
    # Skip validation if running management commands that don't need it
    skip_commands = [
        'makemigrations', 'migrate', 'shell', 'createsuperuser', 
        'collectstatic', 'dumpdata', 'loaddata', 'showmigrations',
        'sqlmigrate', 'dbshell', 'check'
    ]
    
    if len(sys.argv) > 1 and sys.argv[1] in skip_commands and not _env_flag('RUN_PRODUCTION_CHECKS'):
        return
    
    # Only validate in production (DEBUG=False)
    if settings.DEBUG:
        logger.info("Running in DEBUG mode - skipping production security validation")
        return
    
    logger.info("Running production security validation")
    
    errors = []
    warnings = []

    if not getattr(settings, 'PLATFORM_URL', '').startswith('https://'):
        errors.append("PLATFORM_URL must be set to the canonical HTTPS product origin in production.")
    if not getattr(settings, 'PLATFORM_EMAIL', '').strip():
        errors.append("PLATFORM_EMAIL must be set to a monitored product support address in production.")
    
    # 1. SECRET_KEY must be set and not default
    if not settings.SECRET_KEY:
        errors.append("SECRET_KEY environment variable is not set")
    elif settings.SECRET_KEY == 'your-secret-key-here' or len(settings.SECRET_KEY) < 50:
        errors.append("SECRET_KEY appears to be default or weak. Use a strong random key (50+ characters).")
    
    # 2. Database must be PostgreSQL in production (not SQLite)
    db_engine = settings.DATABASES['default']['ENGINE']
    if 'sqlite' in db_engine:
        warnings.append(
            "Using SQLite in production. Recommended: PostgreSQL via DATABASE_URL for better performance and reliability."
        )
    
    # 3. ALLOWED_HOSTS must not be '*'
    if not settings.ALLOWED_HOSTS:
        errors.append("ALLOWED_HOSTS is empty. Set specific production domains.")
    elif settings.ALLOWED_HOSTS == ['*']:
        errors.append(
            "ALLOWED_HOSTS is set to '*' (all hosts). This is a security risk. Set specific domains in production."
        )

    # 3a. Development profiling must never be loaded in production
    profiling_enabled = getattr(settings, 'ENABLE_PROFILING', False)
    silk_loaded = (
        profiling_enabled
        or 'silk' in getattr(settings, 'INSTALLED_APPS', [])
        or 'silk.middleware.SilkyMiddleware' in getattr(settings, 'MIDDLEWARE', [])
    )
    if silk_loaded:
        errors.append(
            "Silk profiling is enabled or loaded while DEBUG=False. Disable ENABLE_PROFILING and remove Silk middleware/apps in production."
        )

    # 3b. CSRF trusted origins should not use wildcards
    wildcard_origins = [origin for origin in settings.CSRF_TRUSTED_ORIGINS if '*' in origin]
    if wildcard_origins:
        errors.append(
            "CSRF_TRUSTED_ORIGINS contains wildcard entries. Use explicit trusted origins only."
        )

    # 3c. Email verification should be mandatory in production
    if getattr(settings, 'ACCOUNT_EMAIL_VERIFICATION', None) != 'mandatory':
        errors.append(
            "ACCOUNT_EMAIL_VERIFICATION must be 'mandatory' in production."
        )
    
    # 4. M-Pesa must be fully configured for production payments
    required_mpesa_env = [
        'MPESA_CONSUMER_KEY',
        'MPESA_CONSUMER_SECRET',
        'MPESA_PASSKEY',
        'MPESA_SHORTCODE',
        'MPESA_CALLBACK_URL',
    ]
    missing_mpesa_env = [name for name in required_mpesa_env if not os.getenv(name)]
    if missing_mpesa_env:
        errors.append(
            "Missing required production M-Pesa environment variables: "
            + ", ".join(missing_mpesa_env)
        )
    if getattr(settings, 'MPESA_ENVIRONMENT', '') != 'production':
        errors.append("MPESA_ENVIRONMENT must be 'production' when DEBUG=False.")
    if getattr(settings, 'MPESA_SHORTCODE', '') == '174379':
        errors.append("MPESA_SHORTCODE is still set to the Safaricom sandbox shortcode.")
    if getattr(settings, 'MPESA_CALLBACK_URL', '') and not settings.MPESA_CALLBACK_URL.startswith('https://'):
        errors.append("MPESA_CALLBACK_URL must use HTTPS in production.")
    
    # 5. Gemini API key should be set (warning only)
    if not settings.GEMINI_API_KEY:
        warnings.append("GEMINI_API_KEY not set. AI features will be disabled.")
    
    # 6. Email configuration is required for account verification and marketplace operations
    if not os.getenv('EMAIL_HOST_USER'):
        errors.append("EMAIL_HOST_USER not set. Production email delivery will fail.")
    if not os.getenv('EMAIL_HOST_PASSWORD'):
        errors.append("EMAIL_HOST_PASSWORD not set. Production email delivery will fail.")

    # 6b. Error monitoring is required for enterprise release readiness
    if not os.getenv('SENTRY_DSN'):
        errors.append("SENTRY_DSN not set. Production errors will rely on platform logs only.")
    sentry_sample_rate = getattr(settings, 'SENTRY_TRACES_SAMPLE_RATE', 0.0)
    if not 0 <= sentry_sample_rate <= 1:
        errors.append("SENTRY_TRACES_SAMPLE_RATE must be between 0 and 1.")

    # 6c. Shared cache is required for rate limits and realtime counters in production
    cache_backend = settings.CACHES.get('default', {}).get('BACKEND', '')
    single_process_cache_backends = (
        'django.core.cache.backends.locmem.LocMemCache',
        'django.core.cache.backends.dummy.DummyCache',
    )
    if cache_backend in single_process_cache_backends:
        errors.append(
            "Production cache backend is not shared. Set REDIS_URL or CACHE_BACKEND/CACHE_LOCATION for a shared cache."
        )

    # 6d. Production media should not depend on ephemeral local filesystem storage
    if not getattr(settings, 'GS_BUCKET_NAME', ''):
        errors.append("GS_BUCKET_NAME not set. Production media storage must use Google Cloud Storage.")
    if getattr(settings, 'GS_PUBLIC_MEDIA', False):
        errors.append(
            "GS_PUBLIC_MEDIA=True exposes uploaded media through public bucket ACLs. "
            "The shared media bucket contains private documents; keep it False and use an explicit public-media backend for public assets."
        )

    # 6e. Document uploads must not silently bypass malware scanning.
    if not getattr(settings, 'CLAMAV_FAIL_CLOSED', False):
        errors.append("CLAMAV_FAIL_CLOSED must be True in production for sensitive document uploads.")
    clamav_host = getattr(settings, 'CLAMAV_HOST', '')
    if not clamav_host:
        errors.append("CLAMAV_HOST is empty. Configure the ClamAV daemon host for production uploads.")
    try:
        clamav_port = int(getattr(settings, 'CLAMAV_PORT', 0))
    except (TypeError, ValueError):
        clamav_port = 0
    if clamav_port <= 0:
        errors.append("CLAMAV_PORT must be a positive integer.")
    
    # 7. Security headers - SSL redirect
    if not settings.SECURE_SSL_REDIRECT:
        errors.append("SECURE_SSL_REDIRECT is False. HTTPS redirect is disabled - security risk!")
    
    # 8. Secure cookies
    if not settings.SESSION_COOKIE_SECURE:
        errors.append("SESSION_COOKIE_SECURE is False. Sessions vulnerable to theft over HTTP!")
    
    if not settings.CSRF_COOKIE_SECURE:
        errors.append("CSRF_COOKIE_SECURE is False. CSRF tokens vulnerable to theft!")
    
    # 9. HSTS should be enabled
    if not getattr(settings, 'SECURE_HSTS_SECONDS', 0):
        warnings.append("SECURE_HSTS_SECONDS is 0. HTTP Strict Transport Security (HSTS) is disabled.")

    # 10. Production CSP should avoid development CDN frontend sources
    dev_script_sources = {
        "https://cdn.tailwindcss.com",
        "https://cdn.jsdelivr.net",
        "https://unpkg.com",
        "https://code.jquery.com",
        "https://cdnjs.cloudflare.com",
    }
    configured_script_sources = set(getattr(settings, 'CSP_SCRIPT_SRC', ()))
    risky_script_sources = sorted(dev_script_sources.intersection(configured_script_sources))
    if risky_script_sources:
        warnings.append(
            "CSP_SCRIPT_SRC includes development/broad CDN script sources in production: "
            + ", ".join(risky_script_sources)
        )

    dev_style_sources = {
        "https://fonts.googleapis.com",
        "https://cdn.jsdelivr.net",
        "https://unpkg.com",
        "https://cdnjs.cloudflare.com",
    }
    configured_style_sources = set(getattr(settings, 'CSP_STYLE_SRC', ()))
    risky_style_sources = sorted(dev_style_sources.intersection(configured_style_sources))
    if risky_style_sources:
        warnings.append(
            "CSP_STYLE_SRC includes development/broad CDN style sources in production: "
            + ", ".join(risky_style_sources)
        )

    dev_font_sources = {
        "https://fonts.gstatic.com",
        "https://cdnjs.cloudflare.com",
    }
    configured_font_sources = set(getattr(settings, 'CSP_FONT_SRC', ()))
    risky_font_sources = sorted(dev_font_sources.intersection(configured_font_sources))
    if risky_font_sources:
        warnings.append(
            "CSP_FONT_SRC includes external font CDN sources in production: "
            + ", ".join(risky_font_sources)
        )

    # 11. Frontend assets should be bundled locally for production.
    frontend_bundle_ready = getattr(settings, 'FRONTEND_ASSET_BUNDLE_READY', False)
    missing_frontend_assets = find_missing_frontend_static_assets()
    if frontend_bundle_ready and missing_frontend_assets:
        errors.append(
            "FRONTEND_ASSET_BUNDLE_READY=True but required local frontend assets are missing: "
            + ", ".join(path for _, path in missing_frontend_assets)
        )
    if not getattr(settings, 'ALLOW_EXTERNAL_FRONTEND_CDN', False) and not frontend_bundle_ready:
        warnings.append(
            "External frontend CDNs are disabled and no local frontend asset bundle is marked ready. "
            + getattr(settings, 'FRONTEND_ASSET_BUNDLE_NOTE', '')
        )
    
    if errors:
        for i, error in enumerate(errors, 1):
            logger.error("Production security error %s: %s", i, error)
        raise ImproperlyConfigured(
            f"{len(errors)} critical security setting(s) missing. See errors above."
        )
    
    if warnings:
        for i, warning in enumerate(warnings, 1):
            logger.warning("Production security warning %s: %s", i, warning)
    
    if not errors and not warnings:
        logger.info("All production security checks passed")
    elif not errors:
        logger.info("Critical production security checks passed with warnings")
