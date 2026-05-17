#!/bin/bash
# =============================================================================
# setup.sh — Initial Project Setup (run once)
# =============================================================================
# Creates necessary directories, sets file permissions,
# and provides quick-start instructions.
#
# Usage:
#   chmod +x scripts/*.sh
#   ./scripts/setup.sh
# =============================================================================

set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "${PROJECT_DIR}"

echo "============================================"
echo "  Export Factory Portal — Setup"
echo "============================================"
echo "  Project directory: ${PROJECT_DIR}"
echo ""

# ---------- Create necessary directories ----------
echo "[1/4] Creating directories..."
mkdir -p backups
mkdir -p logs

# ---------- Check Docker ----------
echo "[2/4] Checking Docker..."
if ! command -v docker &> /dev/null; then
    echo "  ERROR: Docker is not installed!"
    echo "  Install Docker Desktop from https://www.docker.com/products/docker-desktop/"
    exit 1
fi

if ! docker info &> /dev/null; then
    echo "  ERROR: Docker is not running!"
    echo "  Please start Docker Desktop and try again."
    exit 1
fi

# Check Docker Compose
if docker compose version &> /dev/null; then
    DOCKER_COMPOSE="docker compose"
elif command -v docker-compose &> /dev/null; then
    DOCKER_COMPOSE="docker-compose"
else
    echo "  ERROR: Docker Compose is not available!"
    exit 1
fi

echo "  Docker: OK ($(docker --version))"
echo "  Docker Compose: OK (${DOCKER_COMPOSE} $(docker compose version --short 2>/dev/null || echo ''))"

# ---------- Check .env ----------
echo "[3/4] Checking environment..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo "  Created .env from .env.example"
    echo "  ⚠️  Please edit .env and update the passwords!"
else
    echo "  .env already exists."
fi

# ---------- Set script permissions ----------
echo "[4/4] Setting script permissions..."
chmod +x scripts/*.sh 2>/dev/null || true
echo "  Scripts are now executable."

# ---------- Done ----------
echo ""
echo "============================================"
echo "  Setup complete!"
echo "============================================"
echo ""
echo "  Quick start:"
echo ""
echo "    1. Edit .env (update passwords and API keys)"
echo "    2. Start the development environment:"
echo "       ${DOCKER_COMPOSE} up -d"
echo "    3. Open Odoo in your browser:"
echo "       http://localhost:8069"
echo "    4. Create the database and install modules:"
echo "       - website"
echo "       - website_sale"
echo "       - sale"
echo "       - stock"
echo "       - account"
echo "       - product_image_url (custom)"
echo "       - custom_portal (custom)"
echo ""
echo "  For production deployment:"
echo "    ${DOCKER_COMPOSE} -f docker-compose.prod.yml up -d"
echo ""
echo "  To run product import:"
echo "    cd tools && pip install -r requirements.txt"
echo "    python odoo_product_import.py -i products.xlsx -o ../odoo_import/"
echo ""
echo "  To backup database:"
echo "    ./scripts/backup.sh"
echo ""
echo "============================================"
