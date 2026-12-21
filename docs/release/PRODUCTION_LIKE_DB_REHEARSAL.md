# Production-Like DB Rehearsal

This phase proves data, migrations, contenttypes, routes, templates, and domain runtime behavior before a production release.

## Rehearsal Execution Log

### Rehearsal on 2026-07-02 (Sanitized Production Dump)
- **Target DB**: `wakiliplus_rehearsal_prod_clone` (restored from `backups/wakili_db_20260701.dump`)
- **Status**: **PASS**
- **Operator Command**: `$env:DATABASE_URL='postgres://wakili:wakili_pass@127.0.0.1:55432/wakiliplus_rehearsal_prod_clone'; .\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --confirm-cloned-db`
- **Detailed Step Results**:
  - *Django system check*: PASS (14.8s)
  - *Migration plan*: PASS (15.1s)
  - *Apply migrations*: PASS (13.7s, no pending migrations)
  - *Migration drift check*: PASS (14.8s, no drift)
  - *Release audit*: PASS (14.2s, 65 moved models contenttypes verified, 29 critical routes verified, 15 templates successfully rendered, 623 URL entries snapshotted)
  - *Domain test chunks*: PASS (profiles: 86.3s, payments: 46.6s, bookings: 18.7s, community: 130.7s, services: 70.6s, documents: 41.9s, jobs: 49.4s)

---

## Required Target

Use a sanitized production clone or a production-shaped staging database. Do **not** point this at production.

Use `.env.production.example` as the required variable checklist for production and staging secret managers. It is an example template only; keep real values in the deployment platform or secret manager, not in git.

The runner refuses to claim production-like evidence unless the operator confirms the database target:

```powershell
$env:DATABASE_URL = "postgres://user:password@host:5432/wakiliplus_rehearsal"
.\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --confirm-cloned-db
```

For a disposable fresh PostgreSQL rehearsal database that is not cloned from production:

```powershell
$env:DATABASE_URL = "postgres://user:password@host:5432/wakiliplus_rehearsal"
.\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --confirm-rehearsal-db
```

This proves migration/runtime behavior on PostgreSQL, but it is still weaker than a sanitized production clone because it does not prove real data compatibility.

For local developer validation only:

```powershell
.\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --allow-local-sqlite
```

Local SQLite output is useful for checking orchestration, but it is not production-like release evidence.

To isolate a slow or failing domain chunk:

```powershell
.\venv\Scripts\python.exe tools\run_production_like_rehearsal.py --allow-local-sqlite --only-domain-tests --domain payments
```

Repeat `--domain` to run multiple chunks in one invocation.

## What The Runner Proves

- Django system checks pass.
- The migration plan is printable and reviewable.
- Migrations apply with `migrate --noinput`.
- No migration drift exists.
- `release_audit` validates moved-model contenttypes.
- `release_audit` reverses critical named routes.
- A URL snapshot is generated for review.
- Moved templates smoke-render.
- Domain test chunks pass:
  - `profiles.tests`
  - `payments.tests`
  - `bookings.tests`
  - `community.tests`
  - `services.tests`
  - `documents.tests`
  - `jobs.tests`

## Generated Report

By default the runner writes:

```text
scratch/production_like_db_rehearsal_report.md
```

The report includes step results, durations, commands, release checklist items, and rollback notes. Use `--report-path` to write somewhere else.

## Release Checklist

Before production deployment:

- [ ] Confirm the rehearsal database was cloned from production-like data and sanitized.
- [ ] Confirm the rehearsal database can be discarded without data loss.
- [ ] Confirm production/staging secrets cover every key listed in `.env.production.example`.
- [ ] Confirm a pre-release production database backup has been taken.
- [ ] Confirm media/object storage has a restorable snapshot.
- [ ] Review `migrate --plan` output.
- [ ] Confirm `migrate --noinput` passed on the clone.
- [ ] Confirm moved-model contenttypes passed through `release_audit`.
- [ ] Review the generated URL snapshot for unexpected route removals or namespace changes.
- [ ] Confirm moved templates smoke-rendered.
- [ ] Confirm all requested domain chunks passed.
- [ ] Confirm `python tools/run_quality_gate.py` passes on the release commit.
- [ ] Confirm credential rotation/history decision has been recorded.
- [ ] Record release commit SHA and deployable image digest.
- [ ] Assign rollback owner and approval authority.

## Rollback Notes

Preferred rollback is full environment rollback, not ad hoc reverse migrations.

If deployment fails before migrations:

- Stop rollout.
- Redeploy the previous application image.
- No database restore should be needed.

If deployment fails after migrations:

- Put the site in maintenance mode.
- Redeploy the previous application image only if it can run against the migrated schema.
- If the previous image cannot run against the migrated schema, restore the pre-release database dump and media snapshot.
- Do not rely on reverse migrations unless they were rehearsed on the same production-like clone.

Post-rollback smoke:

- `python manage.py check`
- Admin login
- Representative client login
- Representative advocate login
- `/health/`
- `/ready/`
- Document vault list/detail
- Jobs list/detail
- Appointment booking detail
- Payment callback protection
