# Ujuzi.Space Environment Configuration

**Environment Setup and Management**

For the full list of variables and defaults see [CONFIGURATION_REFERENCE.md](CONFIGURATION_REFERENCE.md).
`config/settings/base.py` loads a `.env` file from the project root via `python-dotenv`
(`override=False`, so real environment variables win).

---

## Environments

| Environment | Settings module | Env template |
|-------------|-----------------|--------------|
| **Development** | `config.settings.dev` | `.env.example` → `.env` |
| **Docker development** | `config.settings.dev` | `.env.docker.example` → `.env.docker` |
| **Testing / CI** | `config.settings.test` | none required |
| **Production (VPS)** | `config.settings.prod` | `.env.vps.example` → `.env.vps` |
| **Production (other platforms)** | `config.settings.prod` | `.env.production.example` |

The compatibility module `config.settings` can also be pointed at an overlay with
`UJUZI_SETTINGS=dev|test|prod`.


---

## Development

Requires Python 3.14.

```bash
git clone <repository-url> ujuzi
cd ujuzi

# Windows
py -3.14 -m venv venv
.\venv\Scripts\activate
# Linux/macOS
python3.14 -m venv venv && source venv/bin/activate

pip install -r requirements-dev.txt
cp .env.example .env          # edit as needed

python manage.py migrate --settings=config.settings.dev
python manage.py createsuperuser --settings=config.settings.dev
python manage.py runserver --settings=config.settings.dev
```

- Web: http://127.0.0.1:8000/ · Admin: `/admin/` · API: `/api/v1/` · API docs: `/api/v1/docs/`
- `dev.py` defaults: console email, `ACCOUNT_EMAIL_VERIFICATION=none`, rate limiting off,
  `MPESA_MOCK_ENABLED=True`, in-memory channel layer (set `DEV_USE_REDIS_CHANNELS=true` for Redis).
- `.env.example` points `DATABASE_URL` at a local PostgreSQL (`ujuzi_db`); without `DATABASE_URL`
  the app falls back to SQLite.

---

## Testing

```bash
python manage.py test --settings=config.settings.test
python tools/run_quality_gate.py          # the CI quality gate
```

`test.py` sets safe defaults (`DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`, `MPESA_MOCK_ENABLED`),
uses SQLite unless `POSTGRES_TEST` or `DATABASE_URL_DIRECT` is set, LocMem cache unless
`REDIS_TEST` is set, eager Celery, locmem email and disabled rate limiting.

---

## Production

Production uses `.env.vps` with `compose.vps.yml` (see [VPS_DEPLOYMENT.md](VPS_DEPLOYMENT.md)).
`compose.vps.yml` itself sets `DJANGO_SETTINGS_MODULE`, `DEBUG=False`, `ALLOWED_HOSTS`,
`CSRF_TRUSTED_ORIGINS` (from `DOMAIN`), `DATABASE_URL` (via PgBouncer), `REDIS_URL`,
`CACHE_BACKEND` and the ClamAV settings.

Minimum values to provide:

```env
DOMAIN=example.com
PLATFORM_URL=https://example.com
POSTGRES_DB=ujuzi_db
POSTGRES_USER=ujuzi
POSTGRES_PASSWORD=<openssl rand -hex 32>
SECRET_KEY=<50+ random characters>
JWT_SIGNING_KEY=<openssl rand -hex 32>
DB_FIELD_ENCRYPTION_KEY=<Fernet key>
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
MPESA_ENVIRONMENT=production
MPESA_CONSUMER_KEY=...
MPESA_CONSUMER_SECRET=...
MPESA_PASSKEY=...
MPESA_SHORTCODE=...
MPESA_CALLBACK_URL=https://example.com/webhooks/mpesa/appointment/
FLOWER_PASSWORD=...
```

Optional: `GEMINI_API_KEY`, `GROQ_API_KEY`, `SENTRY_DSN`, `GS_BUCKET_NAME`, Google/Microsoft
OAuth credentials, `PLATFORM_*` / `SOCIAL_*` branding values.

### Production checklist

Mostly enforced by `python manage.py check --deploy`, `config/startup_checks.py` and `api/auth.py` (JWT key):

- [ ] `DEBUG=False`, strong `SECRET_KEY` and `JWT_SIGNING_KEY`
- [ ] `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` explicit (no wildcards)
- [ ] `REDIS_URL` set (required for Channels)
- [ ] `ACCOUNT_EMAIL_VERIFICATION=mandatory` (the default when not debug)
- [ ] All M-Pesa variables set, `MPESA_ENVIRONMENT=production`, HTTPS callback, non-sandbox shortcode
- [ ] `CLAMAV_FAIL_CLOSED=True`
- [ ] `GS_PUBLIC_MEDIA=False`, `GS_QUERYSTRING_AUTH=True` when using GCS
- [ ] `DB_FIELD_ENCRYPTION_KEY` set
- [ ] `SENTRY_DSN` configured
- [ ] Env files are `chmod 600` and never committed

SSL redirect, secure cookies, HSTS and rate limiting are enabled automatically when `DEBUG=False`.

---

## Environment Comparison

| Feature | Development | Testing | Production |
|---------|-------------|---------|------------|
| **DEBUG** | True | True | False |
| **Database** | PostgreSQL or SQLite | SQLite (Postgres opt-in) | PostgreSQL via PgBouncer |
| **Cache / Channels** | LocMem / in-memory | LocMem | Redis |
| **M-Pesa** | Mock (sandbox) | Mock | Live |
| **Email** | Console | locmem | SMTP |
| **Rate limiting** | Off | Off | On |
| **ClamAV** | Fail-open | Fail-open | Fail-closed |

---

## Related Documentation

- [Configuration Reference](CONFIGURATION_REFERENCE.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [VPS Deployment](VPS_DEPLOYMENT.md)
