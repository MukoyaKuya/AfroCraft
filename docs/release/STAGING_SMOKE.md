# Staging Smoke Checks

Use this after staging secrets are loaded and migrations have run against the target environment.

## Command

```powershell
.\venv\Scripts\python.exe tools\run_staging_smoke.py --base-url https://staging.example.com --include-external
```

## What It Checks

- Django `check --deploy --fail-level ERROR` with `config.settings.prod`.
- Staging/production secret parity via `tools/verify_production_secrets.py`.
- Media backup/restore evidence via `tools/verify_media_backup_readiness.py`.
- Route/template release audit with a URL snapshot in `scratch/staging_smoke_url_snapshot.json`.
- Optional SMTP delivery, GCS private-media read/write/delete, and M-Pesa callback/signature readiness.
- Optional deployed HTTP probes for `/health/`, `/ready/`, `/api/v1/openapi.json`, `/`, `/services/`, and `/lawyers/`.

## Evidence To Keep

- Command output from the successful run.
- The generated `scratch/staging_smoke_url_snapshot.json`.
- The generated `scratch/media_backup_readiness_report.md`.
- Provider-side proof for external checks: received SMTP test email, GCS audit/object logs, M-Pesa callback configuration, and Sentry release/environment settings.

Required media evidence variables:

- `MEDIA_BACKUP_URI`
- `MEDIA_BACKUP_SNAPSHOT_AT`
- `MEDIA_RESTORE_DRILL_AT`

If external credentials are not loaded, run without `--include-external` and record the missing provider as an operational blocker rather than production-ready evidence.
