"""
WSGI config for config project.

It exposes the WSGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.exceptions import ImproperlyConfigured
from django.core.wsgi import get_wsgi_application

settings_module = os.environ.get('DJANGO_SETTINGS_MODULE')
valid_settings = {'config.settings.dev', 'config.settings.test', 'config.settings.prod'}
if not settings_module or settings_module not in valid_settings:
    raise ImproperlyConfigured(
        f"DJANGO_SETTINGS_MODULE must be explicitly set to one of {sorted(list(valid_settings))}.\n"
        f"Currently got: {settings_module!r}.\n"
        "To resolve, set the environment variable prior to execution."
    )

application = get_wsgi_application()
