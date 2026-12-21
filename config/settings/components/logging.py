"""Logging configuration component for Ujuzi.Space."""

from config.settings.base import DEBUG

# Logging Configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {
            '()': 'common.logging_utils.JSONFormatter',
        },
        'verbose': {
            'format': '{levelname} {asctime} {module} {message}',
            'style': '{',
            '()': 'logging.Formatter',
        },
        'security': {
            'format': '{asctime} | {levelname} | {message}',
            'style': '{',
        },
    },
    'handlers': {
        # Cloud Run friendly: JSON logs to stdout (production)
        'console_json': {
            'class': 'logging.StreamHandler',
            'formatter': 'json',
            'stream': 'ext://sys.stdout',
        },
        'console_dev': {
            'class': 'logging.StreamHandler',
            'formatter': 'verbose',
        },
        'security_console': {
            'class': 'logging.StreamHandler',
            'formatter': 'security',
        },
    },
    'loggers': {
        'django': {
            'handlers': ['console_json' if not DEBUG else 'console_dev'],
            'level': 'INFO',
            'propagate': True,
        },
        'core': {  # Project specific logger
            'handlers': ['console_json' if not DEBUG else 'console_dev'],
            'level': 'INFO',
            'propagate': True,
        },
        'security': {  # Dedicated security logger
            'handlers': ['console_json' if not DEBUG else 'security_console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}
