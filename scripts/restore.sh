#!/bin/bash
# =============================================================================
# restore.sh — Restore Odoo Database from Backup
# =============================================================================
# Restores a database backup (created by backup.sh) to Odoo.
#
# Usage:
#   ./scripts/restore.sh <backup_file.sql>
#
# Example:
#   ./scripts/restore.sh ./backups/export_factory_20260517_020000.sql
# =============================================================================

set -euo pipefail

# ---------- Configuration ----------
DB_NAME="${DB_NAME:-export_factory}"
DB_USER="${DB_USER:-odoo}"
CONTAINER_ODOO="${CONTAINER_ODOO:-odoo}"
CONTAINER_DB="${CONTAINER_DB:-odoo-db}"

# ---------- Validate input ----------
if [ $# -lt 1 ]; then
    echo "Usage: $0 <backup_file.sql>"
    echo "Available backups:"
    ls -lh ./backups/ 2>/dev/null || echo "  (no backups found)"
    exit 1
fi

BACKUP_FILE="$1"

if [ ! -f "${BACKUP_FILE}" ]; then
    echo "ERROR: Backup file not found: ${BACKUP_FILE}"
    exit 1
fi

echo "============================================"
echo "  Odoo Database Restore"
echo "============================================"
echo "  Backup file: ${BACKUP_FILE}"
echo "  Database:    ${DB_NAME}"
echo ""
read -p "⚠️  This will DROP and recreate the database '${DB_NAME}'. Are you sure? (yes/no): " CONFIRM

if [ "${CONFIRM}" != "yes" ]; then
    echo "Aborted."
    exit 0
fi

# ---------- Stop Odoo to prevent connection conflicts ----------
echo "[1/4] Stopping Odoo..."
docker stop "${CONTAINER_ODOO}" 2>/dev/null || true

# ---------- Drop and recreate database ----------
echo "[2/4] Recreating database: ${DB_NAME}..."
docker exec "${CONTAINER_DB}" psql -U "${DB_USER}" -d postgres -c \
    "DROP DATABASE IF EXISTS \"${DB_NAME}\";"
docker exec "${CONTAINER_DB}" psql -U "${DB_USER}" -d postgres -c \
    "CREATE DATABASE \"${DB_NAME}\" OWNER \"${DB_USER}\";"

# ---------- Restore from backup ----------
echo "[3/4] Restoring database..."
docker cp "${BACKUP_FILE}" "${CONTAINER_DB}:/tmp/restore.dump"
docker exec "${CONTAINER_DB}" pg_restore \
    -U "${DB_USER}" \
    -d "${DB_NAME}" \
    --clean --if-exists \
    /tmp/restore.dump
docker exec "${CONTAINER_DB}" rm -f /tmp/restore.dump

# ---------- Restore filestore if available ----------
TIMESTAMP=$(echo "${BACKUP_FILE}" | grep -oP '\d{8}_\d{6}' || echo "")
if [ -n "${TIMESTAMP}" ]; then
    FILESTORE_BACKUP="./backups/filestore_${TIMESTAMP}.tar.gz"
    if [ -f "${FILESTORE_BACKUP}" ]; then
        echo "[3.5/4] Restoring filestore..."
        docker cp "${FILESTORE_BACKUP}" "${CONTAINER_ODOO}:/tmp/filestore_restore.tar.gz"
        docker exec "${CONTAINER_ODOO}" mkdir -p /var/lib/odoo/filestore/"${DB_NAME}"
        docker exec "${CONTAINER_ODOO}" tar -xzf /tmp/filestore_restore.tar.gz \
            -C /var/lib/odoo/filestore/"${DB_NAME}"
        docker exec "${CONTAINER_ODOO}" rm -f /tmp/filestore_restore.tar.gz
        echo "  Filestore restored."
    fi
fi

# ---------- Restart Odoo ----------
echo "[4/4] Starting Odoo..."
docker start "${CONTAINER_ODOO}"

echo ""
echo "============================================"
echo "  Restore complete!"
echo "  Please wait 30-60s for Odoo to fully start."
echo "============================================"
