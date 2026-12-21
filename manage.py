#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
import time


def normalize_settings_module(value):
    if value is None:
        return None
    normalized = value.strip()
    if '#' in normalized:
        normalized = normalized.split('#', 1)[0].strip()
    return normalized or None


def main():
    """Run administrative tasks."""
    from django.core.exceptions import ImproperlyConfigured
    
    settings_module = normalize_settings_module(os.environ.get('DJANGO_SETTINGS_MODULE'))
    for index, arg in enumerate(sys.argv):
        if arg.startswith('--settings='):
            settings_module = normalize_settings_module(arg.split('=', 1)[1])
            if settings_module is not None:
                sys.argv[index] = f'--settings={settings_module}'
                os.environ['DJANGO_SETTINGS_MODULE'] = settings_module

    valid_settings = {'config.settings.dev', 'config.settings.test', 'config.settings.prod'}
    if not settings_module or settings_module not in valid_settings:
        raise ImproperlyConfigured(
            f"DJANGO_SETTINGS_MODULE must be explicitly set to one of {sorted(list(valid_settings))}.\n"
            f"Currently got: {settings_module!r}.\n"
            "To resolve:\n"
            "  - On Windows: $env:DJANGO_SETTINGS_MODULE='config.settings.dev'\n"
            "  - On Linux/macOS: export DJANGO_SETTINGS_MODULE=config.settings.dev\n"
            "  - Or pass: --settings=config.settings.dev"
        )
    try:
        from django.core.management import execute_from_command_line
        from django.db.utils import OperationalError
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc

    max_retries = int(os.getenv("DB_STARTUP_MAX_RETRIES", "8"))
    delay_seconds = float(os.getenv("DB_STARTUP_RETRY_DELAY_SECONDS", "1.5"))

    for attempt in range(max_retries + 1):
        try:
            execute_from_command_line(sys.argv)
            return
        except OperationalError as exc:
            message = str(exc).lower()
            is_startup_race = "database system is starting up" in message
            if not is_startup_race or attempt >= max_retries:
                raise

            wait_seconds = delay_seconds * (attempt + 1)
            print(
                f"Database not ready yet (attempt {attempt + 1}/{max_retries + 1}); "
                f"retrying in {wait_seconds:.1f}s...",
                file=sys.stderr,
            )
            time.sleep(wait_seconds)


if __name__ == '__main__':
    main()
