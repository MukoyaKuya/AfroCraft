# Cloud Run Deployment - Environment Setup Guide

Production runs on a VPS (see [../VPS_DEPLOYMENT.md](../VPS_DEPLOYMENT.md)). Cloud Run is an
optional alternative: the CD workflow (`.github/workflows/deploy.yml`) contains a commented-out
`deploy-cloud-run` job that deploys the same GHCR image (`ghcr.io/<owner>/ujuzi-space:sha-<sha>`)
using the `GCP_SA_KEY`, `CLOUD_RUN_SERVICE` and `GCP_REGION` secrets.


## Container startup

The Docker image runs `./start.sh`, which:

- defaults `PORT` to `8080`
- selects `config.settings.dev` when `DEBUG` is true, otherwise `config.settings.prod`, unless
  `DJANGO_SETTINGS_MODULE` is already set
- runs migrations **only** when `RUN_MIGRATIONS=true` (otherwise run them separately, e.g. a Cloud Run Job)
- does not run `collectstatic` at runtime (static files are collected at image build time)

If the service fails its startup probe, the usual cause is missing environment variables
(`SECRET_KEY`, `DATABASE_URL`, `ALLOWED_HOSTS`).

## Configure environment variables

Console: Cloud Run → service → **Edit & deploy new revision** → **Variables & Secrets**.

CLI:

```bash
gcloud run deploy <service> \
  --image ghcr.io/<owner>/ujuzi-space:sha-<sha> \
  --region <region> \
  --allow-unauthenticated \
  --set-env-vars="DJANGO_SETTINGS_MODULE=config.settings.prod,DEBUG=False" \
  --set-env-vars="SECRET_KEY=...,DATABASE_URL=postgresql://...,ALLOWED_HOSTS=<host>" \
  --set-env-vars="GS_BUCKET_NAME=<bucket>"
```

### Required
- `SECRET_KEY` - Django secret key (50+ random characters)
- `DATABASE_URL` - PostgreSQL connection string
- `ALLOWED_HOSTS` / `CSRF_TRUSTED_ORIGINS` - Cloud Run URL and custom domain
- `DEBUG=False`

### Recommended
- `REDIS_URL` - Celery broker, cache and Channels layer
- `GS_BUCKET_NAME` (with `GS_PUBLIC_MEDIA=False`, `GS_QUERYSTRING_AUTH=True`) - private media storage
- `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` - email verification and password reset
- `SENTRY_DSN` - error monitoring
- `GEMINI_API_KEY` / `GROQ_API_KEY` - AI project-scoping assistant and document review
- `DB_FIELD_ENCRYPTION_KEY` - column-level encryption key

See [../CONFIGURATION_REFERENCE.md](../CONFIGURATION_REFERENCE.md) for the full list.
