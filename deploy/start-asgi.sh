#!/bin/bash
# Shared ASGI server launcher for Ujuzi.Space (Cloud Run + VPS).

PORT="${PORT:-8080}"
# Default to a higher worker count for production-style loads.
# Override with WEB_CONCURRENCY in environment when needed.
WEB_CONCURRENCY="${WEB_CONCURRENCY:-4}"

if [ "$WEB_CONCURRENCY" -gt 1 ] 2>/dev/null; then
    echo "Starting Gunicorn with ${WEB_CONCURRENCY} Uvicorn workers on 0.0.0.0:${PORT}..."
    exec gunicorn config.asgi:application \
        -k uvicorn.workers.UvicornWorker \
        -w "${WEB_CONCURRENCY}" \
        -b "0.0.0.0:${PORT}" \
        --access-logfile - \
        --forwarded-allow-ips="*" \
        --graceful-timeout 30 \
        --timeout 120
fi

echo "Starting Daphne (ASGI) on 0.0.0.0:${PORT}..."
exec daphne -b 0.0.0.0 -p "${PORT}" config.asgi:application \
    --access-log - \
    --proxy-headers
