# Ujuzi.Space CI/CD Pipeline

**Continuous Integration and Deployment**

Two GitHub Actions workflows live in `.github/workflows/`:

| Workflow | File | Trigger |
|----------|------|---------|
| **CI** | `ci.yml` | Push / PR to `master`, `main`, `develop`; manual dispatch; nightly schedule (`17 1 * * *`) |
| **CD** | `deploy.yml` | Successful completion of **CI** on `main`/`master`; manual dispatch (optional `image_tag` input) |

All Python jobs run on **Python 3.14** (`actions/setup-python@v5`, pip cache) against **Django 6.1**.

---

## CI (`ci.yml`)

| Job | When | What it does |
|-----|------|--------------|
| `commit-lint` | Pull requests | Rejects non-merge commits whose subject does not match Conventional Commits (`feat|fix|refactor|docs|style|test|chore|perf|ci|build|revert`). |
| `quality-gate` | Always | PostgreSQL 15 + Redis 7 service containers; installs `requirements-dev.txt`; fails if `requirements.lock` is stale vs `requirements.txt` (`pip-compile`); runs `python tools/run_quality_gate.py`; runs `pip-audit`. On schedule/dispatch with `include_slow_api`, also runs `tools/run_quality_gate.py --only-slow-api`. |
| `generate-api-docs` | Always | Generates the Postman collection with `tools/generate_postman.py --output docs/api/UjuziSpace.postman_collection.json` and uploads it as an artifact. |
| `ttfb-benchmark` | After quality gate (non-blocking) | Migrates a test DB and runs `tools/run_ttfb_benchmarks.py`; uploads results. |
| `production-check` | `main`/`master` only | Installs `requirements.lock` and runs `python manage.py check --deploy --fail-level ERROR` with `config.settings.prod` and representative production env vars. |

### Quality gate contents

`tools/run_quality_gate.py` (also runnable locally) covers repo hygiene, secret scan, full Ruff, Django checks, release audit, focused domain tests (`sitewide.tests.*`), payment tests, API smoke tests, and pytest security/retainer suites with an 80% coverage threshold on `retainers`/`security`.

```bash
python tools/run_quality_gate.py              # required profile
python tools/run_quality_gate.py --only-slow-api
```

CI test environment highlights: `DJANGO_SETTINGS_MODULE=config.settings.test`, `DATABASE_URL=postgres://ujuzi:ujuzi_pass@localhost:5432/ujuzi_db`, `REDIS_URL=redis://localhost:6379/0`, `MPESA_MOCK_ENABLED=True`.


---

## CD (`deploy.yml`)

1. **CI gate** – skips the run if the triggering CI run did not succeed.
2. **Build & push** – builds the Docker image with Buildx and pushes it to GHCR as `ghcr.io/<owner>/ujuzi-space` with an immutable `sha-<short>` tag.
3. **Deploy to VPS** – over SSH, in `VPS_DEPLOY_PATH`:
   - `docker login ghcr.io`, export `UJUZI_IMAGE` and `IMAGE_TAG`
   - `docker compose -f compose.vps.yml pull migrate web worker beat`
   - `docker compose -f compose.vps.yml run --rm --no-deps migrate` (one-shot migrations before new web containers start)
   - rolling `up -d --no-deps --force-recreate` of `web`, `worker`, `beat`, `flower`
   - `docker image prune -f --filter "until=72h"`
4. **Smoke tests** – `/health/` (up to 5 attempts) and `/ready/` must return HTTP 200.
5. **Sentry release** – created when `SENTRY_AUTH_TOKEN` is set.
6. **Failure notification** – posts a commit comment with rollback commands (re-pull a previous `IMAGE_TAG`, migrate, recreate `web worker beat`).

To roll back, re-run the CD workflow manually with a previous `image_tag` (e.g. `sha-abc1234`).

A Cloud Run deploy job is present but commented out at the bottom of `deploy.yml`; see [deployment/CLOUD_RUN_SETUP.md](deployment/CLOUD_RUN_SETUP.md).


### Required GitHub secrets

| Secret | Purpose |
|--------|---------|
| `VPS_HOST`, `VPS_USER`, `VPS_SSH_KEY` | SSH access to the production VPS |
| `VPS_DEPLOY_PATH` | Project path on the VPS (e.g. `/srv/ujuzi-space`) |
| `DJANGO_SECRET_KEY` | `SECRET_KEY` for the CI production-config check |
| `SENTRY_AUTH_TOKEN`, `SENTRY_ORG`, `SENTRY_PROJECT` | Sentry release tracking (optional) |
| `GCP_SA_KEY`, `CLOUD_RUN_SERVICE`, `GCP_REGION` | Only if the Cloud Run job is enabled |

`scripts/set_github_secrets_local.sh`, `scripts/set_github_secrets_ps.ps1` and `scripts/update_github_secrets.sh` help populate these.

---

## Related Documentation

- [Testing Strategy](TESTING_STRATEGY.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [VPS Deployment](VPS_DEPLOYMENT.md)
- [Monitoring & Observability](MONITORING.md)
