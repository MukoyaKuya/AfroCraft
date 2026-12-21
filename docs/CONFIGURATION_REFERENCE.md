# Ujuzi.Space Configuration Reference

**Environment variables and settings, as read by the code**

Only variables actually read by `config/settings/**`, app code, `start.sh` or `deploy/*.sh` are
listed. Templates: `.env.example` (local), `.env.docker.example` (Docker dev),
`.env.vps.example` (VPS production), `.env.production.example` (generic production).


---

## Settings Modules

| File | Purpose |
|------|---------|
| `config/settings/base.py` | Base configuration (env parsing, apps, middleware, DB, cache, channels, storage) |
| `config/settings/components/*.py` | `auth`, `database`, `logging`, `security`, `third_party` |
| `config/settings/dev.py` / `test.py` / `prod.py` | Environment overlays |
| `config/settings/__init__.py` | Compatibility entrypoint; `UJUZI_SETTINGS=dev|test|prod` selects an overlay, otherwise `base` |

`DJANGO_SETTINGS_MODULE` must be set explicitly for `config/wsgi.py`, `config/asgi.py` and
`config/celery.py` (e.g. `config.settings.prod`).

---

## Core

| Variable | Default | Notes |
|----------|---------|-------|
| `DEBUG` | `False` | |
| `SECRET_KEY` | — | Required unless `DEBUG` (an ephemeral key is generated in debug) |
| `ALLOWED_HOSTS` | `127.0.0.1,localhost,[::1]` when unset | Comma-separated |
| `CSRF_TRUSTED_ORIGINS` | `PLATFORM_URL` if HTTPS | Comma-separated; wildcards rejected in production |
| `CORS_ALLOWED_ORIGINS` | — | `PLATFORM_URL` is prepended when HTTPS |
| `PLATFORM_URL` | `http://127.0.0.1:8000` in debug | Absolute site URL |
| `STAGING_URL` | `''` | |
| `ENABLE_PROFILING` | `False` | Adds `silk` (debug only) |
| `CDN_DOMAIN` | `''` | Prefixes `STATIC_URL`/`MEDIA_URL` and extends CSP when not debug |

## Database

| Variable | Default | Notes |
|----------|---------|-------|
| `DATABASE_URL` | `sqlite:///db.sqlite3` | Parsed by `dj_database_url`; production uses PgBouncer (`pgbouncer:6432`) |
| `DATABASE_URL_DIRECT` | — | Test runs only: bypasses PgBouncer with a direct connection |
| `DATABASE_URL_REPLICA` | — | Adds a `replica` DB; routed by `config.routers.PrimaryReplicaRouter` |
| `CONN_MAX_AGE` | `0` debug / `600` otherwise | |
| `POSTGRES_TEST`, `REDIS_TEST` | — | Test settings only |

Compose files also use `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` to build these URLs.

## Redis, Cache, Celery, Channels

| Variable | Default | Notes |
|----------|---------|-------|
| `REDIS_URL` | — | Required when `DEBUG=False` (Channels layer). Also Celery broker/result backend (fallback `redis://localhost:6379/0`) |
| `CACHE_BACKEND` | Redis if `REDIS_URL`, else LocMem | |
| `CACHE_LOCATION` | `REDIS_URL` / `ujuzi-cache` | |
| `CELERY_TASK_ALWAYS_EAGER` | `true` in debug | |
| `DEV_USE_REDIS_CHANNELS` | `false` | Dev only: use Redis channel layer |

## Authentication & Security

| Variable | Default | Notes |
|----------|---------|-------|
| `ACCOUNT_EMAIL_VERIFICATION` | `none` debug / `mandatory` | Must be `mandatory` in production |
| `ACCOUNT_REAUTHENTICATION_TIMEOUT` | `300` | Seconds |
| `STAFF_MFA_REQUIRED` | `not DEBUG` | Enforced by `security.middleware.StaffMFAMiddleware` |
| `SENSITIVE_ACTION_MFA_REQUIRED`, `SENSITIVE_ACTION_REAUTH_REQUIRED` | `not DEBUG` | |
| `MFA_TOTP_ISSUER` | `PLATFORM_NAME` | |
| `JWT_SIGNING_KEY` | — | Required in production (REST API JWTs) |
| `JWT_ACCESS_TOKEN_MINUTES` / `JWT_REFRESH_TOKEN_DAYS` | `30` / `7` | |
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_OAUTH_CALLBACK_URL` | — | Google sign-in |
| `MICROSOFT_CLIENT_ID`, `MICROSOFT_CLIENT_SECRET`, `MICROSOFT_TENANT` | tenant `common` | Microsoft sign-in |
| `SOCIALACCOUNT_CALLBACK_BASE_URL` | `''` | Pins OAuth redirect base URL behind proxies |
| `TRUSTED_PROXY_IPS` | loopback + `172.16.0.0/12` | IPs/CIDRs trusted for `X-Forwarded-For` |
| `BEHIND_CLOUDFLARE` | `False` | |
| `DB_FIELD_ENCRYPTION_KEY` | — | Fernet key(s), comma-separated for rotation; see [runbooks/database_encryption.md](runbooks/database_encryption.md) |

Non-env security settings (set in code): `SECURE_SSL_REDIRECT`, secure cookies and
`RATELIMIT_ENABLE` follow `not DEBUG`; `SESSION_COOKIE_AGE = 14400`; CSP via `django-csp`.
`python manage.py check --deploy` plus `config/startup_checks.py` validate production config
(set `RUN_PRODUCTION_CHECKS=True` to force).

## Email

| Variable | Default | Notes |
|----------|---------|-------|
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | — | SMTP credentials; host is fixed to `smtp.gmail.com:587` (TLS) in `third_party.py` |
| `DEFAULT_FROM_EMAIL` | `EMAIL_HOST_USER` | |
| `EMAIL_BACKEND` | console | Dev only (`dev.py`); base uses console in debug and SMTP otherwise |

## M-Pesa (Daraja)

| Variable | Default | Notes |
|----------|---------|-------|
| `MPESA_ENVIRONMENT` | `sandbox` in debug | Must be `production` when `DEBUG=False` |
| `MPESA_CONSUMER_KEY`, `MPESA_CONSUMER_SECRET`, `MPESA_PASSKEY` | — | Required in production |
| `MPESA_SHORTCODE` | `174379` in debug | Sandbox shortcode rejected in production |
| `MPESA_CALLBACK_URL` | — | HTTPS in production. Default STK callback for appointment payments: `https://<domain>/webhooks/mpesa/appointment/` (sponsorship and asset-purchase callbacks are built per request) |
| `MPESA_REQUEST_TIMEOUT` | `15.0` | Seconds |
| `MPESA_MOCK_ENABLED` | `True` | Only honoured when `DEBUG=True` |

Platform commission (`PLATFORM_COMMISSION_RATE = 0.07`) and `MIN_PAYOUT_AMOUNT = 50` (KES) are
code constants in `config/settings/components/third_party.py`.

## Storage & Uploads

| Variable | Default | Notes |
|----------|---------|-------|
| `GS_BUCKET_NAME` | `''` | Enables Google Cloud Storage for media |
| `GS_PUBLIC_MEDIA` | `False` | Keep private |
| `GS_QUERYSTRING_AUTH` | `True` | Signed, expiring media URLs |
| `CLAMAV_HOST` / `CLAMAV_PORT` | `localhost` / `3310` | Upload malware scanning |
| `CLAMAV_USE_UNIX_SOCKET` | true when host is local | |
| `CLAMAV_FAIL_CLOSED` | `not DEBUG` | Reject uploads when the scanner is unavailable |
| `DOCUMENT_REVIEW_RETENTION_DAYS` | `30` | Retention for AI document-review uploads |

Private creator documents are served through `/media/creators/documents/<path>`
(`security.protected_media`), which also serves files under the legacy `lawyers/documents/`
storage prefix.

## AI

| Variable | Default | Notes |
|----------|---------|-------|
| `GEMINI_API_KEY` | — | Primary provider (project-scoping assistant, creative contract/brief review) |
| `GROQ_API_KEY` | — | Fallback provider |
| `AI_PROVIDER_STRATEGY` | `hybrid` | `hybrid` (Gemini → Groq), `gemini`, `groq` |
| `LOAD_TEST_AI_MOCK` | `False` | Deterministic local AI responses for load tests |

## Search

| Variable | Default |
|----------|---------|
| `MEILISEARCH_URL` | `http://127.0.0.1:7700` |
| `MEILISEARCH_MASTER_KEY` | `''` |

## Platform Identity

| Variable | Default |
|----------|---------|
| `PLATFORM_NAME` | `Ujuzi.Space` |
| `PLATFORM_TAGLINE` | `Discover African digital talent` |
| `PLATFORM_DESCRIPTION` | `Find and work with African creators, freelancers, and digital professionals.` |
| `PLATFORM_EMAIL`, `PLATFORM_PHONE`, `PLATFORM_WHATSAPP` | `''` |
| `SOCIAL_FACEBOOK`, `SOCIAL_TWITTER`, `SOCIAL_LINKEDIN`, `SOCIAL_INSTAGRAM` | `''` |
| `COMPANY_NAME` | `PLATFORM_NAME` |
| `COMPANY_ADDRESS`, `COMPANY_REGISTRATION` | `''` |

## Frontend & Mobile

| Variable | Default | Notes |
|----------|---------|-------|
| `FRONTEND_ASSET_BUNDLE_READY` | `True` | Startup checks verify pinned local vendor assets |
| `ANDROID_PACKAGE_NAME` | `com.ujuzi.twa` | TWA `/.well-known/assetlinks.json` |
| `ANDROID_SHA256_FINGERPRINTS` | placeholder | Comma-separated |

## Monitoring

| Variable | Default |
|----------|---------|
| `SENTRY_DSN` | — |
| `SENTRY_ENVIRONMENT` | `production` / `development` |
| `SENTRY_RELEASE` | `''` |
| `SENTRY_TRACES_SAMPLE_RATE` | `0.1` / `0.0` in debug |

## Process / Deployment

| Variable | Read by | Notes |
|----------|---------|-------|
| `PORT` | `start.sh`, `deploy/start-asgi.sh` | Default `8080` |
| `RUN_MIGRATIONS` | `start.sh` | Run `migrate` on container start when `true` |
| `WEB_CONCURRENCY` | `deploy/start-asgi.sh` | Gunicorn + Uvicorn workers when > 1, Daphne when 1 |
| `UJUZI_IMAGE`, `IMAGE_TAG` | `compose.vps.yml` | GHCR image reference |
| `DOMAIN`, `ENV_FILE` | `compose.vps.yml` | |
| `PGBOUNCER_MAX_CLIENT_CONN`, `PGBOUNCER_DEFAULT_POOL_SIZE` | `compose.vps.yml` | Defaults `600` / `80` |
| `FLOWER_USER`, `FLOWER_PASSWORD` | `compose.vps.yml` | Flower basic auth |
| `BACKUP_DIR`, `RETENTION_DAYS`, `MEDIA_DIR`, `BACKUP_INCLUDE_RAW_ENV_CONFIG` | `deploy/backup.sh` | See [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md) |
| `DJANGO_SUPERUSER_USERNAME`, `DJANGO_SUPERUSER_EMAIL`, `DJANGO_SUPERUSER_PASSWORD` | `ensure_superuser` command | |

---

## Related Documentation

- [Environment Configuration](ENVIRONMENT_CONFIGURATION.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [VPS Deployment](VPS_DEPLOYMENT.md)
