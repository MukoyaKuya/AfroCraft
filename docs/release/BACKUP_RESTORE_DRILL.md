# Backup / Restore Drill

This phase proves that a PostgreSQL backup can be restored into a disposable database and that the restored database still passes release checks.

## Local Docker Drill

Use this against non-production Docker Postgres databases only:

```powershell
.\venv\Scripts\python.exe tools\run_backup_restore_drill.py `
  --source-db wakiliplus_rehearsal_20260701 `
  --restore-db wakiliplus_restore_drill_20260701 `
  --confirm-disposable-restore-db `
  --django-db-dsn "postgres://user:password@127.0.0.1:55432/wakiliplus_restore_drill_20260701"
```

The restore target is dropped and recreated. The runner refuses targets that do not use a `wakiliplus_restore`, `wakiliplus_drill`, or `wakiliplus_rehearsal` prefix.

## What The Drill Proves

- Docker PostgreSQL is reachable.
- The source database can be dumped with `pg_dump --format=custom`.
- The dump can be restored with `pg_restore` into a fresh disposable database.
- The restored database passes:
  - Django system check
  - `migrate --plan`
  - `migrate --noinput`
  - migration drift check
  - `release_audit`
  - focused domain smoke across payments, bookings, documents, jobs, services, community, and profiles

## What It Does Not Prove

- It does not prove off-site backup recovery unless the dump is copied to external storage and restored from there.
- It does not prove production data compatibility unless the source is a sanitized production clone.
- It does not prove media/object-storage recovery unless media backup is included and restored.

## Environment Config Safety

`deploy/backup.sh` writes `env.config.redacted` by default and only writes raw environment data when:

```bash
BACKUP_INCLUDE_RAW_ENV_CONFIG=true
```

Only use raw env backups when the destination is encrypted and access-controlled. For normal release evidence, redacted config is enough.

## Release Checklist

- [ ] Database dump exists and is restorable.
- [ ] Restored database passes `release_audit`.
- [ ] Restored database passes focused domain smoke.
- [ ] Media backup/snapshot has separate restore proof.
- [ ] Redacted config exists; raw env config is absent unless explicitly approved.
- [ ] Off-site copy exists and retention policy is documented.
- [ ] Restore owner and estimated recovery time are recorded.
