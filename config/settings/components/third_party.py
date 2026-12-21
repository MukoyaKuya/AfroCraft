"""Third-party integrations, branding, Celery, and AI settings for Ujuzi.Space."""

import os

from config.settings.base import DEBUG, ENABLE_PROFILING, TIME_ZONE, _env_float

# M-Pesa Configuration
MPESA_ENVIRONMENT = os.getenv('MPESA_ENVIRONMENT', 'sandbox' if DEBUG else '')
MPESA_CONSUMER_KEY = os.getenv('MPESA_CONSUMER_KEY')
MPESA_CONSUMER_SECRET = os.getenv('MPESA_CONSUMER_SECRET')
MPESA_PASSKEY = os.getenv('MPESA_PASSKEY')
MPESA_SHORTCODE = os.getenv('MPESA_SHORTCODE', '174379' if DEBUG else '')
MPESA_CALLBACK_URL = os.getenv('MPESA_CALLBACK_URL')
MPESA_REQUEST_TIMEOUT = _env_float('MPESA_REQUEST_TIMEOUT', 15.0)

# Platform Fees
PLATFORM_COMMISSION_RATE = 0.07  # Single source of truth for platform fees
MIN_PAYOUT_AMOUNT = 50  # Minimum withdrawal amount (KES)

# Email Configuration
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
DEFAULT_FROM_EMAIL = os.getenv(
    'DEFAULT_FROM_EMAIL',
    os.getenv('EMAIL_HOST_USER', 'noreply@localhost' if DEBUG else ''),
)
EMAIL_HOST_USER = os.getenv('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = os.getenv('EMAIL_HOST_PASSWORD')

if DEBUG:
    EMAIL_BACKEND = 'django.core.mail.backends.console.EmailBackend'


# Google Gemini AI
GEMINI_API_KEY = os.environ.get('GEMINI_API_KEY')


# CKEditor 5 configuration (used by admin migration path).
CKEDITOR_5_CONFIGS = {
    'default': {
        'toolbar': [
            'heading', '|',
            'bold', 'italic', 'underline', 'strikethrough', '|',
            'link', 'blockQuote', 'insertTable', '|',
            'bulletedList', 'numberedList', '|',
            'outdent', 'indent', '|',
            'undo', 'redo'
        ],
        'height': 420,
        'width': '100%',
    },
    'article': {
        'toolbar': [
            'heading', '|',
            'bold', 'italic', 'underline', 'strikethrough', '|',
            'link', 'blockQuote', 'insertTable', 'horizontalLine', '|',
            'bulletedList', 'numberedList', '|',
            'outdent', 'indent', '|',
            'undo', 'redo'
        ],
        'height': 500,
        'width': '100%',
    },
}

# ==========================================
# PLATFORM BRANDING & IDENTITY
# ==========================================

# Platform Information
PLATFORM_NAME = os.getenv('PLATFORM_NAME', 'Ujuzi.Space')
PLATFORM_TAGLINE = os.getenv('PLATFORM_TAGLINE', 'Discover African digital talent')
PLATFORM_DESCRIPTION = os.getenv(
    'PLATFORM_DESCRIPTION',
    'Find and work with African creators, freelancers, and digital professionals.',
)

# Contact Information
PLATFORM_EMAIL = os.getenv('PLATFORM_EMAIL', '')
PLATFORM_PHONE = os.getenv('PLATFORM_PHONE', '')
PLATFORM_WHATSAPP = os.getenv('PLATFORM_WHATSAPP', '')

# Social Media
SOCIAL_FACEBOOK = os.getenv('SOCIAL_FACEBOOK', '')
SOCIAL_TWITTER = os.getenv('SOCIAL_TWITTER', '')
SOCIAL_LINKEDIN = os.getenv('SOCIAL_LINKEDIN', '')
SOCIAL_INSTAGRAM = os.getenv('SOCIAL_INSTAGRAM', '')

# Platform URLs
PLATFORM_URL = os.getenv('PLATFORM_URL', 'http://127.0.0.1:8000' if DEBUG else '').rstrip('/')
STAGING_URL = os.getenv('STAGING_URL', '')

# Business Information
COMPANY_NAME = os.getenv('COMPANY_NAME', PLATFORM_NAME)
COMPANY_ADDRESS = os.getenv('COMPANY_ADDRESS', '')
COMPANY_REGISTRATION = os.getenv('COMPANY_REGISTRATION', '')

# Statistics (Update these regularly)
TOTAL_CREATORS = 0  # Populate from live marketplace data; do not publish a stale claim.

# ==========================================
# CORS CONFIGURATION (API Security)
# ==========================================
# Allow API requests from specific origins
_configured_cors_origins = os.getenv('CORS_ALLOWED_ORIGINS', '')
CORS_ALLOWED_ORIGINS = [
    origin.strip().rstrip('/')
    for origin in _configured_cors_origins.split(',')
    if origin.strip()
]
if PLATFORM_URL.startswith('https://'):
    CORS_ALLOWED_ORIGINS.insert(0, PLATFORM_URL)
if STAGING_URL.startswith('https://'):
    CORS_ALLOWED_ORIGINS.append(STAGING_URL.rstrip('/'))
CORS_ALLOWED_ORIGINS = list(dict.fromkeys(CORS_ALLOWED_ORIGINS))

# Allow credentials (cookies, authorization headers)
CORS_ALLOW_CREDENTIALS = True

# Allowed HTTP methods
CORS_ALLOW_METHODS = [
    'DELETE',
    'GET',
    'OPTIONS',
    'PATCH',
    'POST',
    'PUT',
]

# In development, allow all origins
if DEBUG:
    CORS_ALLOW_ALL_ORIGINS = True

# ==========================================
# SENTRY ERROR MONITORING
# ==========================================
# Production error tracking and performance monitoring
SENTRY_ENVIRONMENT = os.getenv('SENTRY_ENVIRONMENT', 'production' if not DEBUG else 'development')
SENTRY_RELEASE = os.getenv('SENTRY_RELEASE', '').strip()
SENTRY_TRACES_SAMPLE_RATE = _env_float('SENTRY_TRACES_SAMPLE_RATE', 0.1 if not DEBUG else 0.0)

if not DEBUG and os.getenv('SENTRY_DSN'):
    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_options = dict(
        dsn=os.getenv('SENTRY_DSN'),
        integrations=[DjangoIntegration()],
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        send_default_pii=False,
        environment=SENTRY_ENVIRONMENT,
    )
    if SENTRY_RELEASE:
        sentry_options['release'] = SENTRY_RELEASE

    sentry_sdk.init(**sentry_options)

# ==========================================
# CELERY CONFIGURATION (Background Tasks)
# ==========================================
# Celery broker URL (Redis)
CELERY_BROKER_URL = os.getenv('REDIS_URL', 'redis://localhost:6379/0')
CELERY_RESULT_BACKEND = os.getenv('REDIS_URL', 'redis://localhost:6379/0')

# Celery settings
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 30 * 60  # 30 minutes max per task

# Multi-queue routing
CELERY_TASK_DEFAULT_QUEUE = 'default'
CELERY_TASK_QUEUES = {
    'default': {'exchange': 'default', 'routing_key': 'default'},
    'notifications': {'exchange': 'notifications', 'routing_key': 'notifications'},
    'cleanup': {'exchange': 'cleanup', 'routing_key': 'cleanup'},
    'email': {'exchange': 'email', 'routing_key': 'email'},
    'payments': {'exchange': 'payments', 'routing_key': 'payments'},
}

# In development or when workers are not running, execute tasks eagerly
CELERY_TASK_ALWAYS_EAGER = os.getenv('CELERY_TASK_ALWAYS_EAGER', 'true' if DEBUG else 'false').lower() in {'1', 'true', 'yes', 'on'}
CELERY_TASK_EAGER_PROPAGATES = True

# ==========================================
# SILK SQL PROFILING (Development Only)
# ==========================================
# Only enable Silk when explicit profiling is enabled for local diagnostics
SILKY_PYTHON_PROFILER = ENABLE_PROFILING
SILKY_AUTHENTICATION = True  # Require login to access /silk/
SILKY_AUTHORISATION = True  # Require staff permission
SILKY_MAX_REQUEST_BODY_SIZE = 1024  # 1KB max request body to profile
SILKY_MAX_RESPONSE_BODY_SIZE = 1024  # 1KB max response body to profile
SILKY_INTERCEPT_PERCENT = 100 if ENABLE_PROFILING else 0  # Profile all requests only when explicitly enabled


# ==========================================
# AI SERVICE CONFIGURATION
# ==========================================
GROQ_API_KEY = os.environ.get('GROQ_API_KEY')

# Strategy: 'hybrid' (Gemini primary, Groq fallback), 'gemini', 'groq'
AI_PROVIDER_STRATEGY = os.environ.get('AI_PROVIDER_STRATEGY', 'hybrid')

# Local load testing only. When enabled, AI chat uses deterministic local
# responses so stress tests do not consume external AI provider quota.
LOAD_TEST_AI_MOCK = os.environ.get('LOAD_TEST_AI_MOCK', 'False').lower() in {'1', 'true', 'yes', 'on'}

FRONTEND_ASSET_BUNDLE_READY = os.getenv(
    'FRONTEND_ASSET_BUNDLE_READY',
    'True',
).lower() in {'1', 'true', 'yes', 'on'}
FRONTEND_ASSET_BUNDLE_NOTE = os.getenv(
    'FRONTEND_ASSET_BUNDLE_NOTE',
    'Set FRONTEND_ASSET_BUNDLE_READY=True only after Tailwind/HTMX/Chart/FullCalendar/Alpine assets are pinned locally.',
)
FRONTEND_REQUIRED_STATIC_ASSETS = {
    'tailwind': ('vendor/tailwind/tailwind.min.css',),
    'htmx': ('vendor/htmx/htmx.min.js',),
    'alpine': ('vendor/alpine/alpine.min.js',),
    'chartjs': ('vendor/chartjs/chart.umd.min.js',),
    'fullcalendar': ('vendor/fullcalendar/index.global.min.js',),
    'cropperjs': (
        'vendor/cropperjs/cropper.min.css',
        'vendor/cropperjs/cropper.min.js',
    ),
    'dotlottie': (
        'vendor/dotlottie/dotlottie-player.mjs',
        'vendor/dotlottie/gavel-loader.json',
    ),
    'fontawesome': ('vendor/fontawesome-free/css/all.min.css',),
}


# ==========================================
# MOBILE APP (TWA) CONFIGURATION
# ==========================================
ANDROID_PACKAGE_NAME = os.environ.get('ANDROID_PACKAGE_NAME', 'com.ujuzi.twa')
ANDROID_SHA256_FINGERPRINTS = [
    fingerprint.strip() 
    for fingerprint in os.environ.get(
        'ANDROID_SHA256_FINGERPRINTS', 
        '14:6D:E9:83:C5:E9:8F:D6:70:C9:8F:D6:70:C9:8F:D6:70:C9:8F:D6:70:C9:8F:D6:70:C9:8F:D6:70:C9:8F:D6'
    ).split(',') 
    if fingerprint.strip()
]


# ==========================================
# MEILISEARCH SERVICE CONFIGURATION
# ==========================================
MEILISEARCH_URL = os.environ.get('MEILISEARCH_URL', 'http://127.0.0.1:7700')
MEILISEARCH_MASTER_KEY = os.environ.get('MEILISEARCH_MASTER_KEY', '')
