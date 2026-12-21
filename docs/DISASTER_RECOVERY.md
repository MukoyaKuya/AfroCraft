# Ujuzi.Space Disaster Recovery

**Backup and Recovery Procedures**

Production runs on a single VPS (`compose.vps.yml`). Backups and restores are handled by
`deploy/backup.sh` and `deploy/restore.sh`.


---

## Recovery Objectives

| Metric | Target |
|--------|--------|
| **RPO** | 24 hours (daily backup) — lower it by running backups more often |
| **RTO** | 4 hours |

---

## Backups (`deploy/backup.sh`)

Each run creates `${BACKUP_DIR}/<YYYYmmdd_HHMMSS>/` (default `BACKUP_DIR=/var/backups/ujuzi-space`) containing:

| File | Contents |
|------|----------|
| `ujuzi_db.dump` | `pg_dump --format=custom --compress=9 --no-owner`, from `DATABASE_URL` or `POSTGRES_USER`/`POSTGRES_PASSWORD`/`POSTGRES_DB` |
| `ujuzi_db.json` | Fallback `dumpdata` export when no database credentials are set |
| `ujuzi_media.tar.gz` | Archive of `MEDIA_DIR` (default `./media`) |
| `env.config.redacted` | `ENV_FILE` (default `.env.vps`) with values redacted |
| `env.config.sensitive` | Raw env file — only when `BACKUP_INCLUDE_RAW_ENV_CONFIG=true` |
| `MANIFEST.txt` | Timestamp, host, file list |

Backups older than `RETENTION_DAYS` (default 30) are purged.

Recommended cron (see `deploy/backup.sh`):

```cron
15 2 * * * cd /opt/ujuzi-space && sh ./deploy/backup.sh >> /var/log/ujuzi-space-backup.log 2>&1
```

Backups are written unencrypted to local disk. Copy them off the VPS (e.g. a versioned GCS
bucket — `MEDIA_BACKUP_URI` in `.env.production.example`) and encrypt them first; see
[runbooks/database_encryption.md](runbooks/database_encryption.md#5-backup-encryption).
Provider snapshots alone are not a database backup.

When media is stored in GCS (`GS_BUCKET_NAME`), enable object versioning on the bucket.

---

## Recovery (`deploy/restore.sh`)

```bash
./deploy/restore.sh --list                         # list available backups
./deploy/restore.sh --latest --dry-run             # validate without restoring
./deploy/restore.sh --latest                       # restore newest (asks for confirmation)
./deploy/restore.sh --date 20250101_020000 --force # specific backup, non-interactive
```

The script restores the database with `pg_restore --clean --if-exists --no-owner` (or
`migrate` + `loaddata` for JSON backups), extracts the media archive, then runs `migrate`,
`collectstatic` and `clearsessions`.

### Checklist

- [ ] Stop app containers that write to the DB (`web`, `worker`, `beat`)
- [ ] Run `restore.sh --dry-run` against the chosen backup
- [ ] Restore database and media
- [ ] Start containers; verify `/health/` and `/ready/`
- [ ] Smoke-test login, creator directory, bookings and payments
- [ ] Notify stakeholders

### Application rollback

A bad release is rolled back by redeploying a previous GHCR image tag — see
[CI_CD.md](CI_CD.md#cd-deployyml). Migrations are not reversed automatically.

---

## Recovery Testing

Run a restore drill at least monthly on a non-production host
(`./deploy/restore.sh --latest --force`) and record the time taken against the RTO.
`tools/verify_media_backup_readiness.py` checks the `MEDIA_BACKUP_URI`,
`MEDIA_BACKUP_SNAPSHOT_AT` and `MEDIA_RESTORE_DRILL_AT` evidence variables.

---

## Related Documentation

- [VPS Deployment](VPS_DEPLOYMENT.md)
- [Deployment Guide](DEPLOYMENT_GUIDE.md)
- [Monitoring & Observability](MONITORING.md)
- [Database Encryption Runbook](runbooks/database_encryption.md)
