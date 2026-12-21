# Database Encryption at Rest — Runbook

This runbook covers all aspects of encryption for Ujuzi.Space data at rest:
host disk encryption, column-level field encryption, GCS bucket encryption,
PostgreSQL TLS in transit, and backup encryption.


---

## 1. Host-Level Disk Encryption (Primary Protection)

Full-disk encryption (LUKS) on the VPS is the primary layer. It protects all
PostgreSQL data, Redis snapshots, and Docker volumes from physical media theft.

### Setup (Ubuntu/Debian VPS)

> [!CAUTION]
> Disk encryption must be set up when the VPS is first provisioned. Encrypting
> an existing live disk requires taking the server offline.

```bash
# On a fresh VPS before any data is written — typically via cloud provider's
# disk encryption option (preferred) or manual LUKS setup.

# For cloud providers (recommended):
# - AWS: Enable EBS encryption at volume creation (AES-256, AWS-managed or CMK)
# - GCP: All persistent disks are encrypted at rest by default (Google-managed keys)
#   To use Customer Managed Encryption Keys (CMEK):
#   gcloud compute disks create <DISK_NAME> --kms-key <KEY_RESOURCE_ID>
# - DigitalOcean: Enable volume encryption in the Droplet settings

# For bare-metal / VPS without managed encryption — manual LUKS:
# (WARNING: this wipes the disk)
cryptsetup luksFormat /dev/sdb
cryptsetup open /dev/sdb app_data
mkfs.ext4 /dev/mapper/app_data
# Add to /etc/crypttab for auto-unlock with a keyfile (store keyfile securely)
```

### Verify encryption is active

```bash
# For GCP persistent disk:
gcloud compute disks describe <DISK_NAME> --format="get(diskEncryptionKey)"

# For LUKS:
cryptsetup status app_data
```

---

## 2. Column-Level Field Encryption (Application Layer)

Ujuzi.Space uses `common.encrypted_fields.EncryptedTextField` for high-risk
fields that contain PII but are never used in WHERE/ORDER BY clauses:

| Model | Field | Reason |
|---|---|---|
| `AuditLog` | `user_agent` | Raw HTTP User-Agent strings contain browser/OS fingerprints |

If `DB_FIELD_ENCRYPTION_KEY` is unset, the field stores plaintext (see the
module docstring in `common/encrypted_fields.py`); it is required in production.

### Generate an encryption key

```bash
python -c "
from cryptography.fernet import Fernet
print('DB_FIELD_ENCRYPTION_KEY=' + Fernet.generate_key().decode())
"
```

Paste the output into your secret manager or `.env.vps` file.

> [!CAUTION]
> Never commit the key to git. Never store it in Django settings files.
> If the key is lost, encrypted rows cannot be decrypted.

### Set the environment variable

```env
# In .env.vps (production)
DB_FIELD_ENCRYPTION_KEY=your-base64-fernet-key-here
```

### Verify encryption is working

```bash
# After setting the key and running migrations, write an audit log entry,
# then query the raw database value:
docker compose -f compose.vps.yml exec db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "SELECT user_agent FROM audit_log ORDER BY id DESC LIMIT 1;"

# Expected: value starts with "enc:" followed by base64 ciphertext
# e.g. enc:gAAAAA...
```

### Key Rotation

Fernet supports zero-downtime key rotation:

```bash
# 1. Generate a new key
NEW_KEY=$(python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")

# 2. Update DB_FIELD_ENCRYPTION_KEY to include BOTH keys (new first, old second)
#    New key is used for writes; both are tried for reads.
#    In .env.vps:
DB_FIELD_ENCRYPTION_KEY=<new_key>,<old_key>

# 3. Deploy and verify the app starts correctly

# 4. Re-encrypt all rows with the new key:
python manage.py shell -c "
from security.models import AuditLog
# Force re-save of all encrypted rows — EncryptedTextField.get_prep_value
# will encrypt with the first (new) key on save.
for obj in AuditLog.objects.all().iterator():
    AuditLog.objects.filter(pk=obj.pk).update(user_agent=obj.user_agent)
print('Rotation complete')
"

# 5. Remove the old key from DB_FIELD_ENCRYPTION_KEY and redeploy
```

---

## 3. GCS Bucket Encryption (Media at Rest)

Production media files are stored in Google Cloud Storage (`GS_BUCKET_NAME`).

### Default encryption (Google-managed keys)

GCS encrypts all objects at rest by default with AES-256 and Google-managed
keys. No additional configuration is required.

### Customer Managed Encryption Keys (CMEK) — recommended for compliance

```bash
# Create a key ring and key in Cloud KMS
gcloud kms keyrings create ujuzi-keyring --location=europe-north2
gcloud kms keys create ujuzi-gcs-key \
  --location=europe-north2 \
  --keyring=ujuzi-keyring \
  --purpose=encryption

# Set the CMEK on your GCS bucket
gsutil kms authorize -p <PROJECT_ID> -k \
  projects/<PROJECT_ID>/locations/europe-north2/keyRings/ujuzi-keyring/cryptoKeys/ujuzi-gcs-key

gsutil rewrite -k \
  projects/<PROJECT_ID>/locations/europe-north2/keyRings/ujuzi-keyring/cryptoKeys/ujuzi-gcs-key \
  -r gs://<GS_BUCKET_NAME>/
```

### Private bucket policy

Ensure the bucket is **not public**. In `settings`:
```env
GS_PUBLIC_MEDIA=False
GS_QUERYSTRING_AUTH=True
```

This forces all media URLs to be signed, expiring URLs — no direct public access.

---

## 4. PostgreSQL TLS in Transit

PostgreSQL connections between the Django app and PgBouncer, and between PgBouncer
and PostgreSQL, should be encrypted (especially if running on separate hosts).

### Enable SSL on PostgreSQL

```bash
# In postgresql.conf (inside the postgres container):
ssl = on
ssl_cert_file = 'server.crt'
ssl_key_file = 'server.key'

# Or pass via environment variable in compose.vps.yml:
POSTGRES_SSL_CERT_FILE: /etc/ssl/certs/postgres.crt
POSTGRES_SSL_KEY_FILE: /etc/ssl/private/postgres.key
```

### Require SSL in DATABASE_URL

```env
DATABASE_URL=postgres://user:pass@pgbouncer:6432/ujuzi_db?sslmode=require
```

> [!NOTE]
> In the current `compose.vps.yml`, PostgreSQL and PgBouncer are on the same
> Docker network (`backend`) — traffic stays inside the host kernel and is not
> exposed to the network. TLS is most critical when PostgreSQL is on a separate
> host (e.g. managed Cloud SQL).

---

## 5. Backup Encryption

`deploy/backup.sh` writes `ujuzi_db.dump` (pg_dump custom format) and
`ujuzi_media.tar.gz` to `/var/backups/ujuzi-space/<timestamp>/` (unencrypted).
Encrypt before storing offsite:

```bash
# Encrypt backup with GPG (symmetric)
gpg --symmetric --cipher-algo AES256 ujuzi_db.dump

# Decrypt when restoring
gpg --decrypt ujuzi_db.dump.gpg > ujuzi_db.dump
```

Store the GPG passphrase in a separate secret manager, not alongside the backup.

### Backup storage

Production backups are configured via:
```env
MEDIA_BACKUP_URI=gs://your-backup-bucket/backups/
```

Enable object versioning on the backup bucket:
```bash
gsutil versioning set on gs://your-backup-bucket
```

---

## Compliance Checklist

| Control | Status | Notes |
|---|---|---|
| Host disk encryption | ✅ GCP default | All GCP persistent disks AES-256 |
| Column-level PII encryption | ✅ Implemented | AuditLog.user_agent |
| GCS encryption at rest | ✅ GCP default | CMEK optional for stricter compliance |
| PostgreSQL TLS in transit | ⚠️ Same-host only | Enable if DB moves to separate host |
| Backup encryption | ⚠️ Manual | Use GPG on backup files |
| Key management | ⚠️ Env var | Upgrade to Secret Manager for stricter compliance |
