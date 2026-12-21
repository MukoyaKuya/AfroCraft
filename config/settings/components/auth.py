"""Authentication and password validation settings for Ujuzi.Space."""

import os

from config.settings.base import DEBUG


def _env_bool(name, default):
    value = os.getenv(name)
    if value in (None, ""):
        return default
    return value.lower() in {"1", "true", "yes", "on"}


def _env_int(name, default):
    value = os.getenv(name)
    if value in (None, ""):
        return default
    try:
        return int(value)
    except ValueError:
        return default


# Password validation
# https://docs.djangoproject.com/en/6.0/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
        'OPTIONS': {
            'min_length': 12,
        }
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
    # SECURITY: Custom validators for enhanced password security
    {
        'NAME': 'users.password_validators.ComplexityPasswordValidator',
    },
    {
        'NAME': 'users.password_validators.CommonPatternValidator',
    },
]

# Custom User Model
AUTH_USER_MODEL = 'users.User'

# Authentication Backends
AUTHENTICATION_BACKENDS = [
    'django.contrib.auth.backends.ModelBackend',
    'allauth.account.auth_backends.AuthenticationBackend',
]

SITE_ID = 1

# Allauth Settings
ACCOUNT_USER_MODEL_USERNAME_FIELD = 'username'
# Keep login flow aligned with signup fields to avoid account.W001.
ACCOUNT_LOGIN_METHODS = {'email'}
ACCOUNT_SIGNUP_FIELDS = ['email*', 'password1*']
ACCOUNT_UNIQUE_EMAIL = True
ACCOUNT_EMAIL_VERIFICATION = os.getenv(
    'ACCOUNT_EMAIL_VERIFICATION',
    'none' if DEBUG else 'mandatory',
)
ACCOUNT_REAUTHENTICATION_TIMEOUT = _env_int("ACCOUNT_REAUTHENTICATION_TIMEOUT", 300)

# Built-in django-allauth MFA. Enforced for sensitive actions in production.
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_TOTP_ISSUER = os.getenv("MFA_TOTP_ISSUER", os.getenv("PLATFORM_NAME", "Ujuzi.Space"))
MFA_RECOVERY_CODES_SHOW_ONCE = True
SENSITIVE_ACTION_MFA_REQUIRED = _env_bool("SENSITIVE_ACTION_MFA_REQUIRED", not DEBUG)
SENSITIVE_ACTION_REAUTH_REQUIRED = _env_bool("SENSITIVE_ACTION_REAUTH_REQUIRED", not DEBUG)
STAFF_MFA_REQUIRED = _env_bool("STAFF_MFA_REQUIRED", not DEBUG)

# Custom Adapters for Role-based logic
ACCOUNT_ADAPTER = 'accounts.adapters.AccountAdapter'
SOCIALACCOUNT_ADAPTER = 'accounts.adapters.SocialAccountAdapter'

# Provider Specifics
SOCIALACCOUNT_CALLBACK_BASE_URL = os.getenv('SOCIALACCOUNT_CALLBACK_BASE_URL', '').strip()
GOOGLE_OAUTH_CALLBACK_URL = os.getenv('GOOGLE_OAUTH_CALLBACK_URL', '').strip()

SOCIALACCOUNT_PROVIDERS = {
    'google': {
        'APP': {
            'client_id': os.getenv('GOOGLE_CLIENT_ID'),
            'secret': os.getenv('GOOGLE_CLIENT_SECRET'),
            'key': ''
        },
        'SCOPE': ['profile', 'email'],
        'AUTH_PARAMS': {'access_type': 'online'},
        'OAUTH_PKCE_ENABLED': True,
    },
    'microsoft': {
        'APP': {
            'client_id': os.getenv('MICROSOFT_CLIENT_ID'),
            'secret': os.getenv('MICROSOFT_CLIENT_SECRET'),
            'key': ''
        },
        'TENANT': os.getenv('MICROSOFT_TENANT', 'common'),
        'SCOPE': ['User.Read'],
    }
}

# Login URL for @login_required decorator
LOGIN_URL = '/client/login/'
LOGIN_REDIRECT_URL = '/dashboard/' # Default, overridden by adapter logic
LOGOUT_REDIRECT_URL = '/'

# Password reset settings
PASSWORD_RESET_TIMEOUT = 86400  # 24 hours in seconds
