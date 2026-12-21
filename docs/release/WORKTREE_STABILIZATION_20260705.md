# Worktree Stabilization Ledger

Date: 2026-07-05
Status: non-destructive release inventory
Purpose: convert the current dirty worktree from an unknown production risk into an explicit review and release checklist.

## Summary

The worktree contains a broad set of modified and untracked files across settings, API, bookings, payments, profiles, community, services, security, tests, and release tooling. This ledger does not claim the tree is ready to ship by itself. It records the current change surface so production confidence no longer depends on memory or an informal `git status` scan.

Do not deploy directly from this dirty workspace. Cut production releases from a reviewed commit after the groups below are checked and intentionally landed.

## Change Groups

### 1. Production Configuration and Settings

Files:

- `.env.production.example`
- `config/celery.py`
- `config/settings/base.py`
- `config/settings/prod.py`
- `config/settings/test.py`
- `config/settings/components/`
- `config/routers.py`
- `pyproject.toml`
- `requirements.txt`

Review focus:

- Confirm setting extraction in `config/settings/components/` preserves behavior from `base.py`.
- Confirm production refuses unsafe defaults and still supports test/dev environments.
- Confirm Celery task registration and routing remain stable.
- Confirm database router behavior is intentional.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\venv\Scripts\python.exe manage.py check --settings=config.settings.prod --deploy
.\venv\Scripts\python.exe manage.py makemigrations --settings=config.settings.test --check --dry-run
```

### 2. API Hardening and Idempotency

Files:

- `api/errors.py`
- `api/idempotency.py`
- `api/routers/bookings.py`
- `api/routers/jobs.py`
- `common/idempotency.py`
- `sitewide/tests/test_idempotency.py`

Review focus:

- Confirm idempotency keys are scoped by endpoint and user.
- Confirm cached replay behavior does not leak data between users.
- Confirm API error envelopes remain stable.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test sitewide.tests.test_idempotency api.tests --keepdb --verbosity 1
```

### 3. Booking and Appointment Flow

Files:

- `bookings/models.py`
- `bookings/services/appointments.py`
- `bookings/urls.py`
- `bookings/views_appointments.py`
- `bookings/views_payments.py`
- `bookings/migrations/0004_appointment_appt_adv_stat_date_idx_and_more.py`
- `bookings/tests/test_routing_and_availability.py`

Review focus:

- Confirm appointment indexes match hot list/detail queries.
- Confirm M-Pesa callback delegation still validates signatures and amounts.
- Confirm route names and imports remain backward-compatible.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test bookings payments.tests.test_appointment_payment_lifecycle --keepdb --verbosity 1
```

### 4. Payments, Escrow, and M-Pesa

Files:

- `payments/providers/mpesa.py`
- `payments/services.py`
- `payments/tasks.py`
- `payments/urls.py`
- `payments/views/__init__.py`
- `payments/views/escrow.py`
- `payments/tests/test_mpesa_callback_reconciliation.py`

Review focus:

- Confirm callback reconciliation is idempotent.
- Confirm wallet credit paths cannot double-credit.
- Confirm failed and mismatched callbacks remain failed.
- Confirm production M-Pesa callback settings are not optional outside debug/test.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test payments.tests.test_mpesa_callback_reconciliation payments.tests.test_appointment_payment_lifecycle payments.tests.test_escrow_milestone_integration --keepdb --verbosity 1
.\venv\Scripts\python.exe tools\test_mpesa_validation.py
```

### 5. Profiles and Directory Extraction

Files:

- `profiles/admin.py`
- `profiles/models.py`
- `profiles/selectors.py`
- `profiles/signals.py`
- `profiles/urls.py`
- `profiles/views/__init__.py`
- `profiles/views/dashboard.py`
- `profiles/views/directory.py`
- `profiles/views/editing.py`
- `profiles/views/utils.py`
- `profiles/migrations/0005_practicearea_lawfirm_practice_areas_rel.py`
- `profiles/migrations/0006_lawyerprofile_lawyer_city_verif_rate_idx_and_more.py`

Review focus:

- Confirm selector extraction keeps directory filters, sponsorship ordering, and saved-lawyer state intact.
- Confirm new indexes are reflected by migration tests.
- Confirm signal imports do not create duplicate handlers.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test profiles sitewide.tests.test_routes --keepdb --verbosity 1
```

### 6. Community Feed Refactor

Files:

- `community/qa.py`
- `community/selectors.py`
- `community/services.py`

Review focus:

- Confirm feed query behavior is preserved.
- Confirm voting, saved question, answer acceptance, and notification side effects remain permission-safe.
- Confirm pagination and HTMX partial behavior still work.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test community sitewide.tests.test_routes --keepdb --verbosity 1
```

### 7. Documents and Sensitive Actions

Files:

- `documents/views.py`
- `documents/tests/test_document_vault_integration.py`
- `security/decorators.py`
- `templates/account/reauthenticate.html`
- `templates/mfa/`

Review focus:

- Confirm sensitive document actions require reauthentication/MFA as intended.
- Confirm share links remain time-limited and owner checks remain strict.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test documents sitewide.tests.test_sensitive_action_mfa --keepdb --verbosity 1
```

### 8. Security, Media, and Operational Hardening

Files:

- `common/file_validators.py`
- `security/middleware.py`
- `security/tasks.py`
- `sitewide/apps.py`
- `sitewide/tests/test_celery_tasks.py`
- `sitewide/tests/test_operational_tools.py`
- `sitewide/tests/test_virus_scanner.py`
- `tools/run_quality_gate.py`
- `tools/run_staging_smoke.py`
- `tools/verify_media_backup_readiness.py`
- `docs/release/RELEASE_CHECKLIST.md`
- `docs/release/STAGING_SMOKE.md`

Review focus:

- Confirm virus scanning still fails closed in production.
- Confirm staff/admin MFA middleware is not bypassable.
- Confirm quality/staging smoke tooling is deterministic.
- Confirm media backup readiness checks do not require production credentials during local tests unless explicitly requested.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test sitewide.tests.test_virus_scanner sitewide.tests.test_operational_tools sitewide.tests.test_celery_tasks sitewide.tests.test_production_security_config --keepdb --verbosity 1
.\venv\Scripts\python.exe tools\scan_secrets.py
```

### 9. Services Domain

Files:

- `services/admin.py`
- `services/models.py`
- `services/tests.py`
- `services/views.py`
- `services/migrations/0004_backfill_service_icons.py`
- `services/migrations/0006_servicecategory_alter_lawyerservice_options_and_more.py`

Review focus:

- Confirm migrations remain deterministic and do not rewrite historical data unexpectedly.
- Confirm service catalog views still handle empty/default service icon data.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test services --keepdb --verbosity 1
```

### 10. Miscellaneous Routes, Research, and UI

Files:

- `accounts/urls.py`
- `accounts/views/__init__.py`
- `jobs/models.py`
- `jobs/selectors.py`
- `jobs/urls.py`
- `jobs/views/__init__.py`
- `jobs/views/listings.py`
- `jobs/views/management.py`
- `jobs/migrations/0004_legaljob_legaljob_county_status_idx_and_more.py`
- `research/signals.py`
- `research/tasks.py`
- `templates/dashboard/settings.html`
- `sitewide/tests/test_routes.py`
- `sitewide/tests/e2e/`

Review focus:

- Confirm route imports are stable and URL names remain backward-compatible.
- Confirm research task registration does not create Celery import cycles.
- Confirm dashboard settings UI works with MFA/reauth flows.
- Confirm E2E tests are not brittle or environment-dependent.

Required checks:

```powershell
.\venv\Scripts\python.exe manage.py test --settings=config.settings.test accounts jobs research sitewide.tests.test_routes sitewide.tests.e2e --keepdb --verbosity 1
```

## Known Untracked Documentation

Files:

- `docs/COMPREHENSIVE_CODEBASE_AUDIT_20260704.md`
- `docs/COMPREHENSIVE_CODEBASE_AUDIT_20260705.md`
- `docs/release/STAGING_SMOKE.md`

Review focus:

- Keep only current reports that are useful.
- Archive stale reports under `docs/archive/` if they are historical.
- Avoid presenting stale architecture docs as current source of truth.

## Minimum Stabilization Gate

Before treating this worktree as production-candidate:

1. Decide whether these changes land as one release branch or several smaller commits.
2. Run `git diff --stat` and confirm the file groups above still match the actual status.
3. Run the focused tests for every touched domain group.
4. Run the global checks:

```powershell
.\venv\Scripts\python.exe manage.py check --settings=config.settings.test
.\venv\Scripts\python.exe manage.py makemigrations --settings=config.settings.test --check --dry-run
.\venv\Scripts\python.exe tools\scan_secrets.py
.\venv\Scripts\python.exe tools\run_quality_gate.py --skip-tests
```

5. Run the full quality gate before production:

```powershell
.\venv\Scripts\python.exe tools\run_quality_gate.py
```

6. Commit the reviewed groups intentionally.

## Current Status

This ledger fixes the prior audit weakness of an unreviewed, unknown dirty worktree by making the change surface explicit. The physical git worktree remains dirty until the reviewed groups are committed, stashed, or otherwise intentionally resolved.
