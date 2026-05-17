#!/bin/bash
# =============================================================================
# backup.sh — Odoo Database & Filestore Backup
# =============================================================================
# Creates a backup of the Odoo database and filestore.
# Supports both local PostgreSQL and Neon.
#
# Usage:
#   ./scripts/backup.sh              # Auto-detects from .env
#   ./scripts/backup.sh --neon       # Force Neon mode
#   ./scripts/backup.sh --local      # Force local mode
#
# Cron setup:
#   crontab -e
#   0 2 * * * /opt/odoo/scripts/backup.sh >> /var/log/odoo-backup.log 2>&1
# =============================================================================

set -euo pipefail

# ---------- Load .env ----------
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
if [ -f "${PROJECT_DIR}/.env" ]; then
    # shellcheck source=/dev/null
    source "${PROJECT_DIR}/.env"
fi

# ---------- Configuration ----------
BACKUP_DIR="${BACKUP_DIR:-${PROJECT_DIR}/backups}"
RETENTION_DAYS="${RETENTION_DAYS:-30}"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
CONTAINER_ODOO="${CONTAINER_ODOO:-odoo}"

# ---------- Detect database mode ----------
MODE="local"
if [ "${1:-}" = "--neon" ]; then
    MODE="neon"
elif [ "${1:-}" = "--local" ]; then
    MODE="local"
elif [ -n "${NEON_DB_HOST:-}" ]; then
    MODE="neon"
fi

# Set DB params based on mode
if [ "${MODE}" = "neon" ]; then
    DB_NAME="${NEON_DB_NAME:-neondb}"
    DB_HOST="${NEON_DB_HOST}"
    DB_PORT="${NEON_DB_PORT:-5432}"
    DB_USER="${NEON_DB_USER}"
    DB_PASSWORD="${NEON_DB_PASSWORD}"
else
    DB_NAME="export_factory"
    DB_USER="${DB_USER:-odoo}"
    DB_PASSWORD="${DB_PASSWORD:-odoo}"
fi

# ---------- Create backup directory ----------
mkdir -p "${BACKUP_DIR}"

echo "============================================"
echo "  Odoo Backup — ${TIMESTAMP}"
echo "  Database: ${DB_NAME}"
echo "  Mode: ${MODE}"
echo "============================================"

# ---------- 1. Database Dump ----------
DB_BACKUP="${BACKUP_DIR}/${DB_NAME}_${TIMESTAMP}.dump"

if [ "${MODE}" = "neon" ]; then
    # ---------- Neon: pg_dump via a temporary PostgreSQL container ----------
    echo "[1/3] Backing up Neon database: ${DB_NAME}..."
    docker run --rm \
        -e PGPASSWORD="${NEON_DB_PASSWORD}" \
        postgres:16-alpine \
        pg_dump \
        -h "${NEON_DB_HOST}" \
        -p "${NEON_DB_PORT:-5432}" \
        -U "${NEON_DB_USER}" \
        -d "${DB_NAME}" \
        -F c \
        --no-owner \
        -f - > "${DB_BACKUP}"
else
    # ---------- Local PostgreSQL: use db container ----------
    echo "[1/3] Backing up local database: ${DB_NAME}..."
    CONTAINER_DB="${CONTAINER_DB:-odoo-db}"
    docker exec "${CONTAINER_DB}" pg_dump \
        -U "${DB_USER}" \
        -d "${DB_NAME}" \
        -F c \
        -f "/tmp/${DB_NAME}_${TIMESTAMP}.dump"
    docker cp "${CONTAINER_DB}:/tmp/${DB_NAME}_${TIMESTAMP}.dump" "${DB_BACKUP}"
    docker exec "${CONTAINER_DB}" rm -f "/tmp/${DB_NAME}_${TIMESTAMP}.dump"
fi

if [ -f "${DB_BACKUP}" ]; then
    echo "  Database backup: ${DB_BACKUP} ($(du -h "${DB_BACKUP}" | cut -f1))"
else
    echo "  ERROR: Database backup failed!"
    exit 1
fi

# ---------- 2. Filestore Backup ----------
FILESTORE_BACKUP="${BACKUP_DIR}/filestore_${TIMESTAMP}.tar.gz"
echo "[2/3] Backing up filestore..."
if docker ps --format '{{.Names}}' | grep -q "${CONTAINER_ODOO}"; then
    docker exec "${CONTAINER_ODOO}" tar -czf "/tmp/filestore_${TIMESTAMP}.tar.gz" \
        -C /var/lib/odoo/filestore "${DB_NAME}" 2>/dev/null || {
        echo "  WARNING: Filestore backup failed or directory doesn't exist yet."
        FILESTORE_BACKUP=""
    }

    if [ -n "${FILESTORE_BACKUP}" ]; then
        docker cp "${CONTAINER_ODOO}:/tmp/filestore_${TIMESTAMP}.tar.gz" "${FILESTORE_BACKUP}" 2>/dev/null || true
        docker exec "${CONTAINER_ODOO}" rm -f "/tmp/filestore_${TIMESTAMP}.tar.gz" 2>/dev/null || true
        if [ -f "${FILESTORE_BACKUP}" ]; then
            echo "  Filestore backup: ${FILESTORE_BACKUP} ($(du -h "${FILESTORE_BACKUP}" | cut -f1))"
        fi
    fi
else
    echo "  WARNING: Odoo container '${CONTAINER_ODOO}' not running. Skipping filestore."
    FILESTORE_BACKUP=""
fi

# ---------- 3. Cleanup old backups ----------
echo "[3/3] Cleaning up backups older than ${RETENTION_DAYS} days..."
DELETED=$(find "${BACKUP_DIR}" -name "${DB_NAME}_*.dump" -mtime +${RETENTION_DAYS} -print -delete 2>/dev/null | wc -l | tr -d ' ')
DELETED_FS=$(find "${BACKUP_DIR}" -name "filestore_*.tar.gz" -mtime +${RETENTION_DAYS} -print -delete 2>/dev/null | wc -l | tr -d ' ')
echo "  Deleted ${DELETED} old database backups, ${DELETED_FS} old filestore backups."

echo ""
echo "Backup complete! Files in: ${BACKUP_DIR}"
echo "============================================"
