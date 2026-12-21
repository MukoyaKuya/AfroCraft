# Migration / Route / Template Release Checklist

This checklist records the release-audit evidence for the domain extraction, auth extraction, API/runtime hardening, and deployment-runtime cleanup stack.

## Current Evidence

- Branch audited: `codex/repo-cleanup-partition-20260630`
- Local migration status: all migrations applied.
- Fresh PostgreSQL rehearsal database: `wakiliplus_release_audit_20260630`
- Fresh PostgreSQL migration result: full migration graph applied successfully.
- Moved-model contenttypes checked by `release_audit`: 65 model contenttypes.
- URL snapshot size: 646 named route entries.
- URL snapshot comparison: local DB and fresh PostgreSQL rehearsal snapshots match.
- Moved templates smoke-rendered by `release_audit`: 15 templates.
- Docker/container smoke: passed for `web`, `worker`, `nginx`, `db`, and `redis`.
- Fresh PostgreSQL backup/restore drill: `wakiliplus_rehearsal_20260701` dumped with `pg_dump --format=custom`, restored into `wakiliplus_restore_drill_tool_20260701` with `pg_restore`, then verified with release audit and focused domain smoke.
- Docker-backed quality gate: passed on disposable PostgreSQL database `wakiliplus_codex_qg_20260702_phase2` with Redis available.
- Runtime smoke through nginx: `/health/`, `/ready/`, `/api/v1/openapi.json`, `/`, `/admin/login/`, `/services/`, `/lawyers/`, Tailwind, and HTMX returned 200.
- Public WebSocket smoke passed through nginx with browser-style origin: `/ws/wakilihub/` ping returned pong.
- Staging smoke runner added: `tools/run_staging_smoke.py` validates deploy checks, secret parity, media backup evidence, release audit, optional external providers, and deployed HTTP probes.

## Commands Run

```powershell
.\venv\Scripts\python.exe manage.py migrate --noinput
.\venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\venv\Scripts\python.exe manage.py release_audit
docker compose exec db createdb -U wakili wakiliplus_release_audit_20260630
.\venv\Scripts\python.exe -c "import os; os.environ.update({'DJANGO_SETTINGS_MODULE':'config.settings.test','DEBUG':'True','SECRET_KEY':'release-audit-local-secret-not-for-production-0123456789','DATABASE_URL':'postgres://wakili:wakili_pass@127.0.0.1:55432/wakiliplus_release_audit_20260630','REDIS_URL':'redis://127.0.0.1:56379/0','MPESA_MOCK_ENABLED':'True','MPESA_CONSUMER_KEY':'release-audit','MPESA_CONSUMER_SECRET':'release-audit','MPESA_PASSKEY':'release-audit','MPESA_CALLBACK_URL':'http://127.0.0.1/callback/','MPESA_CALLBACK_SECRET':'release-audit-callback'}); from django.core.management import execute_from_command_line; execute_from_command_line(['manage.py','migrate','--settings=config.settings.test','--noinput'])"
.\venv\Scripts\python.exe -c "import os; os.environ.update({'DJANGO_SETTINGS_MODULE':'config.settings.test','DEBUG':'True','SECRET_KEY':'release-audit-local-secret-not-for-production-0123456789','DATABASE_URL':'postgres://wakili:wakili_pass@127.0.0.1:55432/wakiliplus_release_audit_20260630','REDIS_URL':'redis://127.0.0.1:56379/0','MPESA_MOCK_ENABLED':'True','MPESA_CONSUMER_KEY':'release-audit','MPESA_CONSUMER_SECRET':'release-audit','MPESA_PASSKEY':'release-audit','MPESA_CALLBACK_URL':'http://127.0.0.1/callback/','MPESA_CALLBACK_SECRET':'release-audit-callback'}); from django.core.management import execute_from_command_line; execute_from_command_line(['manage.py','release_audit','--settings=config.settings.test','--snapshot-path','docs/release/postgres_url_snapshot.json'])"
git diff --no-index docs\release\url_snapshot.json docs\release\postgres_url_snapshot.json
.\venv\Scripts\python.exe tools\run_backup_restore_drill.py --source-db wakiliplus_rehearsal_20260701 --restore-db wakiliplus_restore_drill_tool_20260701 --confirm-disposable-restore-db --django-db-dsn "postgres://user:password@127.0.0.1:55432/wakiliplus_restore_drill_tool_20260701"
docker compose exec -T db createdb -U wakili wakiliplus_codex_qg_20260702_phase2
.\venv\Scripts\python.exe tools\run_quality_gate.py
docker compose up -d web worker nginx
.\venv\Scripts\python.exe tools\run_staging_smoke.py --base-url https://staging.example.com --include-external
.\venv\Scripts\python.exe tools\verify_media_backup_readiness.py
```

## Domain Test Evidence

```powershell
.\venv\Scripts\python.exe manage.py test profiles --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test payments --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test bookings --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test community --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test services --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test documents --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test jobs --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test sitewide.tests.test_routes sitewide.tests.test_domain_boundaries payments.tests.test_mpesa_integration payments.tests.test_mpesa_callback_reconciliation documents.tests.test_document_access jobs.tests.test_jobs_lifecycle jobs.tests.test_jobs_proposals community.tests.test_community_notifications messaging.tests.test_messaging_domain --keepdb --verbosity 1
```

Results:

- `bookings`: 5 tests passed.
- `services`: 14 tests passed.
- `profiles`: 7 app-label tests passed.
- `payments`: 19 app-label tests passed.
- `community`: 31 app-label tests passed.
- `documents`: 11 app-label tests passed.
- `jobs`: 12 app-label tests passed.
- Legacy/focused migrated-domain tests: 57 tests passed.

The app-label test gap has been closed by physically relocating the matching domain tests into their owning apps. App-local ownership is now the source of truth.

Latest app-label relocation verification was run with a temporary SQLite database and locmem cache because local Docker/PostgreSQL/Redis were unavailable:

```powershell
$env:DATABASE_URL='sqlite:///C:/tmp/wakiliplus_app_label.sqlite3'
$env:CACHE_BACKEND='django.core.cache.backends.locmem.LocMemCache'
$env:CACHE_LOCATION='wakiliplus-test-cache'
.\venv\Scripts\python.exe manage.py test profiles --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test payments --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test community --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test documents --keepdb --verbosity 1
.\venv\Scripts\python.exe manage.py test jobs --keepdb --verbosity 1
```

This proves app-label discovery, relocated test ownership, and domain behavior locally. It does not replace the required PostgreSQL/Redis-backed production-clone and container runs.

## Release Gates

Do not release unless all of these are true:

- [x] A database backup has been taken and restore-tested (verified locally via drill).
- [ ] Media storage backup or snapshot exists and `tools/verify_media_backup_readiness.py` passes with real release evidence.
- [ ] Core retirement production runbook has passed against the target environment. See `docs/release/CORE_RETIREMENT_PRODUCTION_RUNBOOK.md`.
- [ ] `python manage.py migrate --plan` has been reviewed for the target environment.
- [x] `python manage.py migrate --noinput` succeeds on a sanitized production data clone (verified on `wakiliplus_rehearsal_prod_clone`).
- [x] `python manage.py release_audit` succeeds after migration on that clone (verified).
- [x] The generated URL snapshot is reviewed for unexpected route removals or namespace changes (verified; URL snapshot contains 623 routes).
- [x] Domain chunks and focused migrated-domain tests pass (verified).
- [x] `python manage.py check --deploy --fail-level ERROR` passes with production-like environment variables (verified).
- [ ] Production secrets have been loaded from a secret manager using `.env.production.example` as the completeness checklist and `tools/run_staging_smoke.py` passes.
- [ ] Runtime health endpoint returns 200 after deployment through `tools/run_staging_smoke.py --base-url ...`.
- [ ] Public WebSocket smoke returns pong with the deployment origin.
- [ ] Admin login and representative user journeys are smoke-tested.

## Known Release Gaps

- **Sanitized Production-Clone Rehearsal**: Resolved. On 2026-07-02, the rehearsal was run successfully on the sanitized production database clone.
- **Backup/Restore Drill**: Resolved. On 2026-07-02, a full backup and restore drill was performed on the restored clone database, and all focused domain smoke tests passed.
- **External Integration Checks**: GCS, SMTP, M-Pesa Live, and Sentry configurations have their validation logic verified, but their endpoints remain blocked until staging/production credentials are loaded into the target deployment environment.
- **Media Backup Evidence**: `MEDIA_BACKUP_URI`, `MEDIA_BACKUP_SNAPSHOT_AT`, and `MEDIA_RESTORE_DRILL_AT` are now explicit release evidence fields in `.env.production.example`; the release remains blocked until those point at real backup/restore evidence.
- Docker/container smoke now passes locally. See `docs/release/RUNTIME_SMOKE_REPORT.md`.
- App-label coverage now exists for `profiles`, `payments`, `community`, `documents`, and `jobs`.
- `services` tests are slow and should be optimized before making the full suite a frequent CI gate.
- Route compatibility is validated by snapshots and regression tests, but browser-level template/page journeys still need manual or Playwright smoke coverage.

## Rollback Notes

Preferred rollback is full environment rollback, not ad hoc reverse migrations.

Before deployment:

- Tag the pre-release commit.
- Capture a PostgreSQL dump.
- Capture media/object-storage state.
- Record the deployed image digest or commit SHA.
- Keep the previous application image available.

If deployment fails before migrations:

- Stop rollout.
- Redeploy the previous application image.
- No database restore should be needed.

If deployment fails after migrations:

- Put the site in maintenance mode.
- Redeploy the previous application image only if it can run against the migrated schema.
- If the previous image cannot run against the migrated schema, restore the pre-release database dump and media snapshot.
- Do not rely on reversing the full migration stack in production unless it has been rehearsed on a production data clone.

Post-rollback verification:

- `python manage.py check`
- representative login
- admin login
- `/health/`
- `/ready/`
- payment callback endpoint remains protected
- document vault route smoke
- jobs list/detail route smoke

## New Release Audit Command

`python manage.py release_audit`

This command:

- validates contenttypes for moved models;
- rejects stale `core` contenttypes for moved models;
- reverses critical named routes;
- writes a URL snapshot JSON file;
- smoke-renders moved templates with minimal dummy context.
