#!/bin/bash
# =============================================================================
# neon_setup.sh — One-time Neon Database Preparation
# =============================================================================
# Parses your Neon connection string and writes .env automatically.
#
# Usage:
#   ./scripts/neon_setup.sh
#   ./scripts/neon_setup.sh "postgresql://user:pass@host/db"
# =============================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
ENV_FILE="${PROJECT_DIR}/.env"

echo "============================================"
echo "  Neon Database Setup for Odoo"
echo "============================================"
echo ""

# ---------- Parse connection string ----------
CONN_STR="${1:-}"

if [ -z "${CONN_STR}" ]; then
    echo "Paste your Neon connection string."
    echo "You can find it at:"
    echo "  https://console.neon.tech/app/projects/wild-water-77527947"
    echo "  → Connection Details → Copy the connection string"
    echo ""
    echo "It looks like:"
    echo "  postgresql://neondb_owner:xxx@ep-xxx.neon.tech/neondb?sslmode=require"
    echo ""
    read -r CONN_STR
fi

# Strip leading/trailing whitespace
CONN_STR=$(echo "${CONN_STR}" | xargs)

# Validate it starts with postgresql://
if [[ ! "${CONN_STR}" =~ ^postgresql:// ]]; then
    echo "ERROR: Connection string must start with postgresql://"
    echo "Got: ${CONN_STR}"
    exit 1
fi

# ---------- Parse ----------
# Remove the protocol prefix
WITHOUT_PROTO="${CONN_STR#postgresql://}"
# Remove query parameters (everything after ?)
WITHOUT_PROTO="${WITHOUT_PROTO%%\?*}"

# Extract password@host:port/database
# Format: user:password@host:port/database
USER_PASS="${WITHOUT_PROTO%%@*}"
REST="${WITHOUT_PROTO#*@}"

USER="${USER_PASS%%:*}"
PASS="${USER_PASS#*:}"

# Extract database from the end
DBNAME="${REST##*/}"
# Remove database from REST to get host:port
HOST_PORT="${REST%/*}"

# Extract port if present
if [[ "${HOST_PORT}" == *:* ]]; then
    HOST="${HOST_PORT%%:*}"
    PORT="${HOST_PORT#*:}"
else
    HOST="${HOST_PORT}"
    PORT="5432"
fi

echo "Parsed connection string:"
echo "  Host:      ${HOST}"
echo "  Port:      ${PORT}"
echo "  User:      ${USER}"
echo "  Password:  ${PASS:0:8}..."
echo "  Database:  ${DBNAME}"
echo ""

# ---------- Fix pooler host → direct host ----------
# Neon pooler host contains "-pooler", Odoo needs direct connection
if [[ "${HOST}" == *"-pooler"* ]]; then
    DIRECT_HOST=$(echo "${HOST}" | sed 's/-pooler//')
    echo "⚠️  Detected pooler address: ${HOST}"
    echo "   Odoo needs direct connection. Switching to: ${DIRECT_HOST}"
    HOST="${DIRECT_HOST}"
    echo ""
fi

# ---------- Write to .env ----------
if [ ! -f "${ENV_FILE}" ]; then
    cp "${PROJECT_DIR}/.env.example" "${ENV_FILE}"
    echo "Created .env from .env.example"
fi

if [[ "$OSTYPE" == "darwin"* ]]; then
    sed -i '' "s|^NEON_DB_HOST=.*|NEON_DB_HOST=${HOST}|" "${ENV_FILE}"
    sed -i '' "s|^NEON_DB_PORT=.*|NEON_DB_PORT=${PORT}|" "${ENV_FILE}"
    sed -i '' "s|^NEON_DB_USER=.*|NEON_DB_USER=${USER}|" "${ENV_FILE}"
    sed -i '' "s|^NEON_DB_PASSWORD=.*|NEON_DB_PASSWORD=${PASS}|" "${ENV_FILE}"
    sed -i '' "s|^NEON_DB_NAME=.*|NEON_DB_NAME=${DBNAME}|" "${ENV_FILE}"
else
    sed -i "s|^NEON_DB_HOST=.*|NEON_DB_HOST=${HOST}|" "${ENV_FILE}"
    sed -i "s|^NEON_DB_PORT=.*|NEON_DB_PORT=${PORT}|" "${ENV_FILE}"
    sed -i "s|^NEON_DB_USER=.*|NEON_DB_USER=${USER}|" "${ENV_FILE}"
    sed -i "s|^NEON_DB_PASSWORD=.*|NEON_DB_PASSWORD=${PASS}|" "${ENV_FILE}"
    sed -i "s|^NEON_DB_NAME=.*|NEON_DB_NAME=${DBNAME}|" "${ENV_FILE}"
fi

echo "✅ .env updated!"
echo ""

# ---------- Next steps ----------
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "  Before starting Odoo, make sure to:"
echo ""
echo "  1. Enable extensions in Neon SQL Editor:"
echo "     https://console.neon.tech/app/projects/wild-water-77527947 → SQL Editor"
echo ""
echo "     CREATE EXTENSION IF NOT EXISTS pg_trgm;"
echo "     CREATE EXTENSION IF NOT EXISTS unaccent;"
echo "     CREATE EXTENSION IF NOT EXISTS uuid-ossp;"
echo ""
echo "  2. Ensure the role has CREATEDB privilege:"
echo "     ALTER ROLE ${USER} CREATEDB;"
echo ""
echo "  3. Start Odoo with Neon:"
echo "     docker compose -f docker-compose.yml -f docker-compose.neon.yml up -d"
echo ""
echo "  4. Open http://localhost:8069"
echo "     Select database: ${DBNAME}"
echo ""
echo "============================================"
