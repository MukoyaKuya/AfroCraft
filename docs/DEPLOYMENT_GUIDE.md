# Ujuzi.Space Deployment Guide

**Production Deployment Overview**

Ujuzi.Space is a Django 6.1 / Python 3.14 ASGI application (Gunicorn + Uvicorn workers on the
VPS via `deploy/start-asgi.sh`, Daphne when `WEB_CONCURRENCY=1`) with Celery workers, PostgreSQL 15 (via PgBouncer), Redis 7 and ClamAV. The Docker image is built from
`Dockerfile` (`python:3.14-slim-bookworm`).


---

## Deployment Targets

| Method | Use case | Definition | Guide |
|--------|----------|------------|-------|
| **VPS (Docker Compose)** | Production | `compose.vps.yml`, `.env.vps.example`, `deploy/` | [VPS_DEPLOYMENT.md](VPS_DEPLOYMENT.md) |
| **Docker Compose (local)** | Development | `docker-compose.yml` + `docker-compose.override.yml`, `.env.docker.example` | below |
| **Cloud Run** | Optional alternative | commented-out job in `.github/workflows/deploy.yml`, `start.sh` | [deployment/CLOUD_RUN_SETUP.md](deployment/CLOUD_RUN_SETUP.md) |

Production releases are automated by the CD workflow: CI passes → image pushed to GHCR as
`ghcr.io/<owner>/ujuzi-space:sha-<short>` → SSH deploy to the VPS. See [CI_CD.md](CI_CD.md).

---

## Settings Modules

| Module | Used by |
|--------|---------|
| `config.settings.dev` | Local development, `docker-compose.yml` |
| `config.settings.test` | Tests and CI |
| `config.settings.prod` | `compose.vps.yml`, `deploy/*.sh`, `start.sh` when `DEBUG` is false |

`config/wsgi.py`, `config/asgi.py` and `config/celery.py` require `DJANGO_SETTINGS_MODULE` to be
set explicitly. The compatibility entrypoint `config.settings` routes to an overlay based on
`UJUZI_SETTINGS` (`dev`/`test`/`prod`), falling back to `base`; new automation should use
`config.settings.<environment>` directly.

---

## Production (VPS) Summary

Services in `compose.vps.yml`: `db`, `redis`, `pgbouncer`, `migrate` (one-shot:
`deploy/migrate.sh` runs `migrate` + `collectstatic`), `web` (`deploy/start-vps.sh`), `worker`
(queues `default,email,payments,notifications,cleanup`), `beat`, `flower` (`/flower`),
`clamav`, `caddy` (TLS, static and media serving via `deploy/Caddyfile`).

Required configuration lives in `.env.vps` (copy of `.env.vps.example`); see
[CONFIGURATION_REFERENCE.md](CONFIGURATION_REFERENCE.md) for every variable.

---

## Local Docker Compose

```bash
cp .env.docker.example .env.docker
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```

`web` runs `./start.sh` with `RUN_MIGRATIONS=true` and is published on `127.0.0.1:8080`
(override file); the nginx proxy listens on `127.0.0.1:8001`. Postgres, Redis and ClamAV are
exposed on `127.0.0.1:55432`, `56379` and `53310`.

---

## Post-Deployment Verification

```bash
curl -fsS https://<domain>/health/   # liveness
curl -fsS https://<domain>/ready/    # readiness (database + cache)
```

The CD workflow runs both checks automatically. Also confirm the homepage, `/creators/`,
login, and an M-Pesa sandbox payment where applicable.

---

## Rollback

Re-run the CD workflow with a previous `image_tag`, or on the VPS:

```bash
export UJUZI_IMAGE=ghcr.io/<owner>/ujuzi-space
export IMAGE_TAG=sha-<previous>
docker compose -f compose.vps.yml pull migrate web worker beat
docker compose -f compose.vps.yml run --rm --no-deps migrate
docker compose -f compose.vps.yml up -d --no-deps --force-recreate web worker beat
```

Migrations are not reversed automatically; restore from backup if a migration must be undone
(see [DISASTER_RECOVERY.md](DISASTER_RECOVERY.md)).

---

## Maintenance

```bash
# Logs
docker compose -f compose.vps.yml logs -f web worker

# Django shell / management commands
docker compose -f compose.vps.yml exec web python manage.py <command>
```

---

## Related Documentation

- [VPS Deployment](VPS_DEPLOYMENT.md)
- [CI/CD Pipeline](CI_CD.md)
- [Configuration Reference](CONFIGURATION_REFERENCE.md)
- [Environment Configuration](ENVIRONMENT_CONFIGURATION.md)
- [Monitoring & Observability](MONITORING.md)
- [Disaster Recovery](DISASTER_RECOVERY.md)
