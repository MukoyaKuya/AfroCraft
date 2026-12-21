# Use a pinned Python runtime supported by Django 6.1.
# Minor patch may float within 3.14.x-slim-bookworm; avoid untagged `python:3.14-slim`.
FROM python:3.14-slim-bookworm

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN groupadd -r appgroup && useradd -r -g appgroup -d /app -s /sbin/nologin appuser

# Layer 1: Install Python dependencies from the fully pinned lockfile
# (CI fails if requirements.lock is stale relative to requirements.txt).
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

# Layer 2: Copy project source (cached unless source files change)
COPY --chown=appuser:appgroup . .

# Layer 3: Collect static files (build-time snapshot — caught early, overwritten at runtime if needed)
RUN export DJANGO_SETTINGS_MODULE=config.settings.dev && \
    export SECRET_KEY=dummy-build-only-not-for-production && export DEBUG=True && \
    python manage.py collectstatic --noinput && \
    chown -R appuser:appgroup /app/staticfiles

# Ensure media directory exists and is owned by appuser so the named volume
# inherits correct permissions at container start.
RUN mkdir -p /app/media && chown -R appuser:appgroup /app/media

# Make start scripts executable
RUN chmod +x start.sh deploy/start-asgi.sh deploy/start-vps.sh deploy/migrate.sh

# Switch to non-root user
USER appuser

# Healthcheck against the internal health endpoint on the configured runtime port.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/health/' % os.environ.get('PORT', '8080'))" || exit 1

# Run the application
CMD ["./start.sh"]
