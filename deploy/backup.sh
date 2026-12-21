#!/bin/bash
# =============================================================================
# Ujuzi.Space Automated Backup Script
# =============================================================================
# Creates timestamped backups of:
#   1. PostgreSQL database (pg_dump custom format)
#   2. Media files (tar.gz)
#   3. Environment configuration (redacted .env copy by default)
#
# Recommended cron: 15 2 * * * cd /opt/ujuzi-space && sh ./deploy/backup.sh \
#                     >> /var/log/ujuzi-space-backup.log 2>&1
# =============================================================================

set -euo pipefail

# ── Configuration (override via environment variables) ─────────────────────
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ujuzi-space}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
ENV_FILE="${ENV_FILE:-.env.vps}"
BACKUP_INCLUDE_RAW_ENV_CONFIG="${BACKUP_INCLUDE_RAW_ENV_CONFIG:-false}"
DATE_STAMP="$(date +%Y%m%d_%H%M%S)"
BACKUP_PATH="${BACKUP_DIR}/${DATE_STAMP}"

# ── Prerequisites check ────────────────────────────────────────────────────
command -v pg_dump >/dev/null 2>&1 || { echo "ERROR: pg_dump not found. Install postgresql-client."; exit 1; }
command -v tar     >/dev/null 2>&1 || { echo "ERROR: tar not found."; exit 1; }

mkdir -p "${BACKUP_PATH}"

echo "[${DATE_STAMP}] Starting Ujuzi.Space backup..."

# ── 1. Database backup (custom format — compressed, supports pg_restore) ───
if [ -n "${DATABASE_URL:-}" ]; then
    echo "  → Dumping database from DATABASE_URL..."
    pg_dump "${DATABASE_URL}" \
        --format=custom \
        --compress=9 \
        --no-owner \
        --file="${BACKUP_PATH}/ujuzi_db.dump" \
        2>&1
    echo "  ✓ Database dump: ${BACKUP_PATH}/ujuzi_db.dump"
elif [ -n "${POSTGRES_USER:-}" ] && [ -n "${POSTGRES_PASSWORD:-}" ]; then
    echo "  → Dumping database using PGPASSWORD..."
    PGPASSWORD="${POSTGRES_PASSWORD}" pg_dump \
        -h "${PGHOST:-localhost}" \
        -p "${PGPORT:-5432}" \
        -U "${POSTGRES_USER}" \
        -d "${POSTGRES_DB:-ujuzi_db}" \
        --format=custom \
        --compress=9 \
        --no-owner \
        --file="${BACKUP_PATH}/ujuzi_db.dump" \
        2>&1
    echo "  ✓ Database dump: ${BACKUP_PATH}/ujuzi_db.dump"
else
    echo "  ⚠ WARNING: DATABASE_URL not set. Attempting Django dumpdata..."
    python manage.py dumpdata --natural-foreign --natural-primary \
        --output="${BACKUP_PATH}/ujuzi_db.json" 2>&1
    echo "  ✓ Database dump (JSON): ${BACKUP_PATH}/ujuzi_db.json"
fi

# ── 2. Media files backup ──────────────────────────────────────────────────
MEDIA_DIR="${MEDIA_DIR:-./media}"
if [ -d "${MEDIA_DIR}" ] && [ "$(find "${MEDIA_DIR}" -type f 2>/dev/null | head -c1)" ]; then
    tar czf "${BACKUP_PATH}/ujuzi_media.tar.gz" \
        --exclude="*.pyc" \
        -C "$(dirname "${MEDIA_DIR}")" \
        "$(basename "${MEDIA_DIR}")" \
        2>&1
    echo "  ✓ Media archive: ${BACKUP_PATH}/ujuzi_media.tar.gz"
else
    echo "  − Media directory empty or missing; skipping."
fi

# ── 3. Environment configuration (redacted by default) ─────────────────────
if [ -f "${ENV_FILE}" ]; then
    sed 's/=.*/=REDACTED/' "${ENV_FILE}" > "${BACKUP_PATH}/env.config.redacted"
    echo "  ✓ Redacted config backed up: ${BACKUP_PATH}/env.config.redacted"

    if [ "${BACKUP_INCLUDE_RAW_ENV_CONFIG}" = "true" ]; then
        cp "${ENV_FILE}" "${BACKUP_PATH}/env.config.sensitive"
        chmod 600 "${BACKUP_PATH}/env.config.sensitive"
        echo "  ⚠ Raw env config included by explicit opt-in: ${BACKUP_PATH}/env.config.sensitive"
    else
        echo "  − Raw env config skipped. Set BACKUP_INCLUDE_RAW_ENV_CONFIG=true only for encrypted, access-controlled backups."
    fi
else
    echo "  − ${ENV_FILE} not found; skipping config backup."
fi

# ── 4. Backup manifest ─────────────────────────────────────────────────────
{
    echo "Backup Timestamp: ${DATE_STAMP}"
    echo "Host: $(hostname)"
    echo "Files:"
    ls -lh "${BACKUP_PATH}/"
} > "${BACKUP_PATH}/MANIFEST.txt"

echo "  ✓ Manifest: ${BACKUP_PATH}/MANIFEST.txt"

# ── 5. Cleanup old backups ─────────────────────────────────────────────────
if [ "${RETENTION_DAYS}" -gt 0 ]; then
    REMOVED=$(find "${BACKUP_DIR}" -maxdepth 1 -type d -mtime "+${RETENTION_DAYS}" -exec rm -rf {} + -print | wc -l)
    if [ "${REMOVED}" -gt 0 ]; then
        echo "  − Purged ${REMOVED} backup(s) older than ${RETENTION_DAYS} days."
    fi
fi

echo "[${DATE_STAMP}] Backup complete — ${BACKUP_PATH}"
