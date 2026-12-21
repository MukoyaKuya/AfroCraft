#!/bin/bash
# =============================================================================
# Ujuzi.Space Restore Drill Script
# =============================================================================
# Restores a backup produced by deploy/backup.sh.
#
# Usage:
#   # List available backups
#   ./deploy/restore.sh --list
#
#   # Restore the most recent backup (interactive confirmation)
#   ./deploy/restore.sh --latest
#
#   # Restore a specific backup by timestamp
#   ./deploy/restore.sh --date 20250101_020000
#
#   # Dry-run: validate backup without restoring
#   ./deploy/restore.sh --latest --dry-run
#
#   # Non-interactive (for drills / automation)
#   ./deploy/restore.sh --latest --force
# =============================================================================

set -euo pipefail

# ── Configuration ──────────────────────────────────────────────────────────
BACKUP_DIR="${BACKUP_DIR:-/var/backups/ujuzi-space}"
ENV_FILE="${ENV_FILE:-.env.vps}"
DRY_RUN=false
FORCE=false

# ── Colors ─────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'; NC='\033[0m'

info()  { echo -e "${GREEN}✓${NC} $1"; }
warn()  { echo -e "${YELLOW}⚠${NC} $1"; }
error() { echo -e "${RED}✗${NC} $1"; }

# ── Usage ──────────────────────────────────────────────────────────────────
usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Options:
  --list          List all available backups
  --latest        Restore the most recent backup
  --date <stamp>  Restore a specific backup (e.g., 20250101_020000)
  --dry-run       Validate backup files without restoring
  --force         Skip confirmation prompts (for automated drills)
  --help          Show this message

Examples:
  ./deploy/restore.sh --list
  ./deploy/restore.sh --latest --dry-run
  ./deploy/restore.sh --date 20250101_020000 --force
EOF
    exit 0
}

# ── Parse arguments ────────────────────────────────────────────────────────
MODE=""
DATE_STAMP=""

while [[ $# -gt 0 ]]; do
    case "$1" in
        --list)     MODE="list"; shift ;;
        --latest)   MODE="latest"; shift ;;
        --date)     MODE="date"; DATE_STAMP="$2"; shift 2 ;;
        --dry-run)  DRY_RUN=true; shift ;;
        --force)    FORCE=true; shift ;;
        --help)     usage ;;
        *)          echo "Unknown option: $1"; usage ;;
    esac
done

# ── List backups ───────────────────────────────────────────────────────────
list_backups() {
    if [ ! -d "${BACKUP_DIR}" ]; then
        error "Backup directory does not exist: ${BACKUP_DIR}"
        exit 1
    fi
    echo "Available backups in ${BACKUP_DIR}:"
    echo ""
    for dir in $(find "${BACKUP_DIR}" -maxdepth 1 -type d -name "????????_??????" | sort -r); do
        stamp=$(basename "${dir}")
        manifest="${dir}/MANIFEST.txt"
        if [ -f "${manifest}" ]; then
            head -2 "${manifest}" | while read -r line; do echo "  ${line}"; done
        fi
        echo "  Directory: ${dir}"
        echo "  Contents: $(ls -lh "${dir}" 2>/dev/null | awk '{print $5, $9}' | tail -n +2 | tr '\n' ', ')"
        echo ""
    done
}

# ── Select backup ──────────────────────────────────────────────────────────
select_backup() {
    if [ "${MODE}" = "latest" ]; then
        BACKUP_PATH=$(find "${BACKUP_DIR}" -maxdepth 1 -type d -name "????????_??????" | sort -r | head -1)
        if [ -z "${BACKUP_PATH}" ]; then
            error "No backups found in ${BACKUP_DIR}"
            exit 1
        fi
    elif [ "${MODE}" = "date" ]; then
        BACKUP_PATH="${BACKUP_DIR}/${DATE_STAMP}"
        if [ ! -d "${BACKUP_PATH}" ]; then
            error "Backup not found: ${BACKUP_PATH}"
            echo "Run --list to see available backups."
            exit 1
        fi
    else
        usage
    fi
    echo "Selected backup: ${BACKUP_PATH}"
}

# Backups taken before the Ujuzi.Space rename use "wakiliplus_*" file names.
# Prefer the new name and fall back to the legacy one so old backups still restore.
backup_file() {
    if [ -f "${BACKUP_PATH}/ujuzi_$1" ]; then
        echo "${BACKUP_PATH}/ujuzi_$1"
    elif [ -f "${BACKUP_PATH}/wakiliplus_$1" ]; then
        echo "${BACKUP_PATH}/wakiliplus_$1"
    else
        echo "${BACKUP_PATH}/ujuzi_$1"
    fi
}

# ── Validate backup ────────────────────────────────────────────────────────
validate_backup() {
    local errors=0

    # Check database dump
    if [ -f "$(backup_file db.dump)" ]; then
        info "Database dump found (custom format)"
    elif [ -f "$(backup_file db.json)" ]; then
        info "Database dump found (JSON format)"
    else
        warn "No database dump found in backup"
        errors=$((errors + 1))
    fi

    # Check media archive
    if [ -f "$(backup_file media.tar.gz)" ]; then
        info "Media archive found"
        # Test archive integrity
        if tar tzf "$(backup_file media.tar.gz)" >/dev/null 2>&1; then
            info "Media archive integrity check passed"
        else
            error "Media archive is corrupt"
            errors=$((errors + 1))
        fi
    else
        warn "No media archive found in backup (may be expected)"
    fi

    # Check config
    if [ -f "${BACKUP_PATH}/env.config.redacted" ]; then
        info "Redacted environment config found"
    elif [ -f "${BACKUP_PATH}/env.config.sensitive" ]; then
        warn "Sensitive raw environment config found; ensure backup storage is encrypted and access-controlled"
    else
        warn "No environment config found in backup"
    fi

    # Check manifest
    if [ -f "${BACKUP_PATH}/MANIFEST.txt" ]; then
        info "Backup manifest found"
    else
        warn "No manifest found"
    fi

    return "${errors}"
}

# ── Restore database ───────────────────────────────────────────────────────
restore_database() {
    # Source environment to get DATABASE_URL
    if [ -f "${ENV_FILE}" ]; then
        set -a; source "${ENV_FILE}"; set +a
    fi

    if [ -f "$(backup_file db.dump)" ]; then
        echo "  → Restoring database from custom dump..."
        if [ "${DRY_RUN}" = false ]; then
            if [ -n "${DATABASE_URL:-}" ]; then
                pg_restore --clean --if-exists --no-owner \
                    -d "${DATABASE_URL}" \
                    "$(backup_file db.dump)" 2>&1
                info "Database restored from custom dump"
            else
                warn "DATABASE_URL not set; skipping database restore"
            fi
        else
            info "[DRY RUN] Would run: pg_restore --clean --if-exists $(backup_file db.dump)"
        fi
    elif [ -f "$(backup_file db.json)" ]; then
        echo "  → Restoring database from JSON dump..."
        if [ "${DRY_RUN}" = false ]; then
            python manage.py migrate --noinput 2>&1
            python manage.py loaddata "$(backup_file db.json)" 2>&1
            info "Database restored from JSON dump"
        else
            info "[DRY RUN] Would run: python manage.py loaddata $(backup_file db.json)"
        fi
    fi
}

# ── Restore media ──────────────────────────────────────────────────────────
restore_media() {
    if [ -f "$(backup_file media.tar.gz)" ]; then
        MEDIA_DIR="${MEDIA_DIR:-./media}"
        echo "  → Restoring media files..."
        if [ "${DRY_RUN}" = false ]; then
            mkdir -p "${MEDIA_DIR}"
            tar xzf "$(backup_file media.tar.gz)" \
                --directory="$(dirname "${MEDIA_DIR}")" 2>&1
            info "Media files restored"
        else
            info "[DRY RUN] Would extract: $(backup_file media.tar.gz)"
        fi
    fi
}

# ── Post-restore steps ─────────────────────────────────────────────────────
post_restore() {
    if [ "${DRY_RUN}" = false ]; then
        echo "  → Running post-restore steps..."
        python manage.py migrate --noinput 2>&1 || true
        python manage.py collectstatic --noinput --clear 2>&1 || true
        python manage.py clearsessions 2>&1 || true
        info "Post-restore steps complete"
    else
        info "[DRY RUN] Would run: migrate, collectstatic, clearsessions"
    fi
}

# ── Main ───────────────────────────────────────────────────────────────────
echo "=========================================="
echo " Ujuzi.Space Restore Drill"
echo "=========================================="
echo ""

if [ "${MODE}" = "list" ]; then
    list_backups
    exit 0
fi

select_backup
echo ""

# Validate
echo "── Validating backup ─────────────────────"
if ! validate_backup; then
    error "Backup validation failed. Aborting."
    exit 1
fi
echo ""

# Confirmation
if [ "${DRY_RUN}" = false ] && [ "${FORCE}" = false ]; then
    echo "── Confirmation ──────────────────────────"
    echo "This will OVERWRITE the current database and media files."
    echo "Backup to restore: $(basename "${BACKUP_PATH}")"
    read -r -p "Continue? [y/N] " response
    if [[ ! "${response}" =~ ^[Yy]$ ]]; then
        echo "Aborted."
        exit 0
    fi
    echo ""
fi

# Restore
echo "── Restoring ──────────────────────────────"
restore_database
restore_media
post_restore
echo ""

if [ "${DRY_RUN}" = true ]; then
    echo "=========================================="
    echo " Dry-run complete — no changes made."
    echo "=========================================="
else
    echo "=========================================="
    echo " Restore complete from: $(basename "${BACKUP_PATH}")"
    echo "=========================================="
fi
