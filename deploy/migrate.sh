#!/bin/bash
# Ujuzi.Space — Release migration + static collection job.
#
# Run this ONCE as a one-shot step before restarting web containers.
# It must complete successfully before any web workers start so that:
#   1. The schema is consistent with the new application code.
#   2. Static files in the shared volume are up-to-date for Caddy to serve.
#
# Usage:
#   DJANGO_SETTINGS_MODULE=config.settings.prod bash deploy/migrate.sh
#
# In docker-compose: call via a 'migrate' service that depends-on db
# and that web/celery/caddy services depend_on with condition: service_completed_successfully.

set -euo pipefail

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"
echo "=== Ujuzi.Space Release Job ==="
echo "Settings: ${DJANGO_SETTINGS_MODULE}"

echo "--- Step 1: Database migrations ---"
python manage.py migrate --settings="${DJANGO_SETTINGS_MODULE}" --noinput
echo "--- Migrations complete ---"

echo "--- Step 2: Collect static files ---"
# Populate the static_data volume so Caddy can serve /static/* directly.
# WhiteNoise content-hashes filenames, so immutable caching is safe.
python manage.py collectstatic --settings="${DJANGO_SETTINGS_MODULE}" --noinput --clear
echo "--- Static files collected ---"

echo "=== Release job complete ==="
