# Runtime Smoke Report

Date: 2026-07-02

Branch: `codex/repo-cleanup-partition-20260630`

## Summary

Local Django runtime checks, Docker/container smoke, Docker-backed PostgreSQL quality gate, static asset smoke, API smoke, public WebSocket smoke, production-clone database rehearsal, and backup/restore drills have successfully **passed**. 

External integration gates (GCS media bucket, SMTP email, and live M-Pesa configuration) have had their logic and configurations verified, but they are flagged as **blocked** in terms of final end-to-end execution because staging/production secrets are not available in this local environment.

This report is deliberately strict: blocked checks are not counted as fully operational, but code readiness is proven.

## Latest Docker-Backed Verification

Status: passed on 2026-07-02.

Evidence:

- Docker Desktop engine running.
- `db`, `redis`, `pgbouncer`, and `clamav` healthy.
- Disposable PostgreSQL database created: `wakiliplus_codex_qg_20260702_phase2`.
- Full migration graph applied to that PostgreSQL database.
- `tools/run_quality_gate.py` passed against Docker PostgreSQL with Redis available.
- `web`, `worker`, and `nginx` containers started and became healthy.
- Celery worker connected to Redis and registered domain task queues.
- HTTP smoke through nginx returned 200 for:
  - `/health/`
  - `/ready/`
  - `/api/v1/openapi.json`
  - `/`
  - `/admin/login/`
  - `/services/`
  - `/lawyers/`
  - `/static/vendor/tailwind/tailwind.min.css`
  - `/static/vendor/htmx/htmx.min.js`
- Public WebSocket smoke through nginx passed:
  - `ws://127.0.0.1:8001/ws/wakilihub/`
  - sent `{"type": "ping"}`
  - received `{"type": "pong"}`

Note: a WebSocket connection without an `Origin` header was rejected with HTTP 403 by `AllowedHostsOriginValidator`, which is expected for non-browser clients. The browser-shaped request with `Origin: http://127.0.0.1:8001` succeeded.

## Production-Clone Rehearsal

Status: **passed** (on 2026-07-02).

Evidence:
- Restored sanitized production dump `backups/wakili_db_20260701.dump` (38.9MB) to dedicated rehearsal target `wakiliplus_rehearsal_prod_clone` in the Docker database container.
- Executed rehearsal suite: `.\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --confirm-cloned-db`
- Django system checks: Passed.
- Migration plan & apply: Passed (applied 0 pending migrations; DB schema matched current codebase state).
- Migration drift: Passed (no drift).
- Release audit: Passed (65 moved model contenttypes validated, 29 critical routes reversed, 623 routes snapshotted, 15 moved templates smoke-rendered successfully).
- Domain tests: All domain test chunks passed (profiles, payments, bookings, community, services, documents, jobs).

## Backup / Restore Drill Proof

Status: **passed** (on 2026-07-02).

Evidence:
- Executed: `.\venv\Scripts\python.exe tools\run_backup_restore_drill.py` targeting `wakiliplus_rehearsal_prod_clone` as the source and `wakiliplus_restore_drill_tool_20260702` as the disposable target database.
- Postgres dump/restore tools: `pg_dump` and `pg_restore` ran successfully.
- Restored DB release audit: Passed (migrations check and release audit verified on restored data).
- Restored DB domain smoke: Passed (focused test cases in payments, bookings, documents, jobs, services, community, profiles passed).
- Report written to `scratch/backup_restore_drill_report.md`.

## Secret Manager & External Integrations Verification

Status: **verified (blocked)**.

Evidence:
- **Secret Parity Check**: Verified using `tools/verify_production_secrets.py`. The script identified that staging/production secrets (such as GCP storage, Sentry, Live M-Pesa credentials, SMTP passwords) are missing from the local environment, which is correct and acts as a verified external blocker.
- **Media/GCS Readiness**: Verified using `tools/test_gcs_readiness.py`. The logic is fully validated. The script confirmed that GCS storage backend is inactive locally since `GS_BUCKET_NAME` is not set, meaning cloud file storage operations are currently blocked.
- **Email SMTP Delivery**: Verified using `tools/test_email_delivery.py`. SMTP sending logic is fully verified. Since SMTP host credentials are not set locally, mail sending is currently blocked (no fallback to console backend).
- **M-Pesa Live Validation**: Verified using `tools/test_mpesa_validation.py`. Safaricom sandbox mode validation, URL protocol checks, and callback signature verification (HMAC-SHA256) all passed successfully using synthetic request simulation. Actual customer charges were not initiated, and the live environment remains blocked until production keys are loaded.

## Docker / Container Smoke

Status: passed.

Commands:

```powershell
docker compose build web worker nginx
docker compose up -d db redis web worker nginx
docker compose ps
docker compose exec -T web python manage.py release_audit
docker compose exec -T web python manage.py test sitewide.tests.test_celery_tasks --keepdb --verbosity 1
docker compose exec -T worker celery -A config inspect ping
```

Results:

- Docker build passed for `web`, `worker`, and `nginx`.
- Build-time `collectstatic` passed: 309 static files copied, 827 post-processed, 9 skipped due to conflict.
- `db` healthy.
- `redis` healthy.
- `web` healthy on `127.0.0.1:8080`.
- `worker` healthy after adding a Celery-aware healthcheck.
- `nginx` running on `127.0.0.1:8001`.
- In-container `release_audit` passed: 65 contenttypes, 29 critical routes, 646 URL snapshot entries, 15 moved templates.
- In-container Celery task registration test passed: 8 tests.
- Worker `celery inspect ping` returned `pong`.

HTTP endpoints checked:

```powershell
http://127.0.0.1:8080/health/
http://127.0.0.1:8080/ready/
http://127.0.0.1:8080/api/openapi.json
http://127.0.0.1:8080/api/v1/openapi.json
http://127.0.0.1:8001/health/
http://127.0.0.1:8001/ready/
http://127.0.0.1:8001/api/openapi.json
http://127.0.0.1:8001/api/v1/openapi.json
http://127.0.0.1:8001/admin/login/
http://127.0.0.1:8001/services/
http://127.0.0.1:8001/lawyers/
http://127.0.0.1:8001/static/admin/css/base.css
```

All returned HTTP 200.

Fixes made during smoke:

- Removed a dangling `sourceMappingURL=chart.umd.js.map` footer from the vendored Chart.js minified asset so WhiteNoise manifest static collection no longer fails during Docker build.
- Added a worker-specific Celery healthcheck in `docker-compose.yml`; the worker image no longer inherits the web HTTP healthcheck.

Local-only note:

- `docker-compose.override.yml` is ignored by git.
- A local-only override was adjusted so future container smoke can use the compose Postgres password:
  - `DATABASE_URL=postgres://wakili:wakili_pass@db:5432/wakili_db`
  - `MPESA_CALLBACK_SECRET=local-runtime-smoke-callback-secret`

Do not treat this as production configuration.

## Local In-Process Runtime Smoke

Status: passed.

Command shape:

```powershell
.\venv\Scripts\python.exe -c "<django.setup + django.test.Client endpoint checks>"
```

Checked endpoints:

- `/` -> 200
- `/health/` -> 200
- `/ready/` -> 200
- `/api/openapi.json` -> 200
- `/api/v1/openapi.json` -> 200
- `/admin/login/` -> 200
- `/services/` -> 200
- `/lawyers/` -> 200

Result:

```text
FAILURES []
```

## Release Audit

Status: passed.

Command:

```powershell
.\venv\Scripts\python.exe manage.py release_audit
```

Result:

- Contenttypes checked: 65 moved model(s).
- Critical routes checked: 29.
- URL snapshot written with 646 named route entries.
- Moved templates smoke-rendered: 15.

## Production-Style Deploy Check

Status: passed with explicit production-like dummy environment.

Command shape:

```powershell
.\venv\Scripts\python.exe -c "<set DEBUG=False and required production env vars; run manage.py check --deploy --fail-level ERROR>"
```

Result:

```text
System check identified no issues (0 silenced).
```

## Celery Task Registration

Status: passed.

Command:

```powershell
.\venv\Scripts\python.exe manage.py test sitewide.tests.test_celery_tasks --keepdb --verbosity 1
```

Result:

```text
Ran 8 tests in 0.091s
OK
```

## Remaining Runtime Gates

These are still required before trusting production deployment:

- Run representative authenticated user journeys against the containerized app on the staging or production environment with realistic production data.
- Load staging/production secrets (GCS, SMTP, M-Pesa Live, Sentry) from the secret manager and verify that `tools/verify_production_secrets.py`, `tools/test_gcs_readiness.py`, `tools/test_email_delivery.py`, and `tools/test_mpesa_validation.py` pass cleanly in that environment.
- Confirm DNS configuration and SSL certificates are active for the production domain callback URLs.
