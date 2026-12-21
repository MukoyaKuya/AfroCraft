#!/bin/bash

# Cloud Run startup script - Fast startup mode

echo "========================================="
echo "Starting Ujuzi.Space on Cloud Run"
echo "========================================="

# Check if PORT is set
if [ -z "$PORT" ]; then
    echo "WARNING: PORT not set, defaulting to 8080"
    export PORT=8080
fi

echo "PORT is set to: $PORT"

if [ -z "$DJANGO_SETTINGS_MODULE" ]; then
    if [ "$DEBUG" = "True" ] || [ "$DEBUG" = "true" ] || [ "$DEBUG" = "1" ]; then
        export DJANGO_SETTINGS_MODULE=config.settings.dev
    else
        export DJANGO_SETTINGS_MODULE=config.settings.prod
    fi
fi

echo "DJANGO_SETTINGS_MODULE is set to: $DJANGO_SETTINGS_MODULE"

# Only run migrations if explicitly requested via RUN_MIGRATIONS=true
if [ "$RUN_MIGRATIONS" = "true" ]; then
    echo "Running migrations (RUN_MIGRATIONS=true)..."
    python manage.py migrate --settings="$DJANGO_SETTINGS_MODULE" --noinput
    echo "Migrations complete!"
else
    echo "Skipping migrations (set RUN_MIGRATIONS=true to run)"
    echo "Note: You can run migrations separately via Cloud Run Jobs"
fi

# Static files are compiled at build time inside the Dockerfile.
# Runtime collectstatic is removed to support read-only, horizontally scaled container deploys.

echo "Starting application server..."

exec bash ./deploy/start-asgi.sh
