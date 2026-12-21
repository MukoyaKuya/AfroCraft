#!/bin/bash
# VPS startup script for Ujuzi.Space
set -e

echo "=== Ujuzi.Space VPS Startup ==="

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings.prod}"
echo "DJANGO_SETTINGS_MODULE is set to: ${DJANGO_SETTINGS_MODULE}"

# IMPORTANT: Migrations are intentionally NOT run here.
# Run migrations as a one-shot pre-release job using deploy/migrate.sh BEFORE
# restarting web containers. Running migrations inside the web container is
# unsafe for horizontal scaling (multiple pods race to migrate simultaneously).
# See deploy/migrate.sh and compose.vps.yml 'migrate' service.

# Static files are compiled at build time inside the Dockerfile.
# Runtime collectstatic is removed to support read-only, horizontally scaled container deploys.

# Start ASGI server (Gunicorn+Uvicorn workers by default; Daphne when WEB_CONCURRENCY=1)
exec bash ./deploy/start-asgi.sh
