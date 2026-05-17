#!/bin/bash
# =============================================================================
# deploy.sh — First-time server setup & deploy
# =============================================================================
# Run on a fresh Alibaba Cloud ECS instance (Alibaba Cloud Linux 3).
#
# Usage:
#   curl -fsSL https://raw.githubusercontent.com/YOUR_USER/export-factory-portal/main/scripts/deploy.sh | bash
#   OR
#   scp deploy.sh root@YOUR_SERVER_IP:/root/ && ssh root@YOUR_SERVER_IP "bash /root/deploy.sh"
#
# Prerequisites:
#   - Fresh ECS with root SSH access
#   - Security group: open ports 22, 80, 443
# =============================================================================

set -euo pipefail

# ---------- Config ----------
PROJECT_DIR="/opt/odoo"
GIT_REPO="https://github.com/YOUR_USER/export-factory-portal.git"
GIT_BRANCH="main"
DOMAIN="portal.yourcompany.com"   # <-- change this

# ---------- Colors ----------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[INFO]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
error() { echo -e "${RED}[ERROR]${NC} $*"; exit 1; }

# ---------- Check root ----------
if [ "$(id -u)" -ne 0 ]; then
    error "Please run as root"
fi

echo "============================================"
echo "  Odoo Export Factory Portal — Deploy"
echo "============================================"
echo ""

# ---------- Step 1: System update ----------
info "Updating system packages..."
yum update -y -q 2>/dev/null || dnf update -y -q 2>/dev/null || apt update -y -q 2>/dev/null

# ---------- Step 2: Install Docker ----------
info "Installing Docker..."
if command -v docker &>/dev/null; then
    info "Docker already installed, skipping..."
else
    # Detect package manager
    if command -v yum &>/dev/null; then
        yum install -y -q yum-utils
        yum-config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
        yum install -y -q docker-ce docker-ce-cli containerd.io docker-compose-plugin
    elif command -v dnf &>/dev/null; then
        dnf install -y -q dnf-utils
        dnf config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
        dnf install -y -q docker-ce docker-ce-cli containerd.io docker-compose-plugin
    elif command -v apt-get &>/dev/null; then
        apt-get install -y -q ca-certificates curl gnupg
        install -m 0755 -d /etc/apt/keyrings
        curl -fsSL https://mirrors.aliyun.com/docker-ce/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://mirrors.aliyun.com/docker-ce/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | tee /etc/apt/sources.list.d/docker.list > /dev/null
        apt-get update -q
        apt-get install -y -q docker-ce docker-ce-cli containerd.io docker-compose-plugin
    fi
fi

systemctl enable docker
systemctl start docker
info "Docker installed: $(docker --version)"

# ---------- Step 3: Install Git ----------
info "Installing Git..."
if ! command -v git &>/dev/null; then
    yum install -y -q git 2>/dev/null || dnf install -y -q git 2>/dev/null || apt-get install -y -q git
fi
info "Git installed: $(git --version)"

# ---------- Step 4: Clone project ----------
info "Cloning project to ${PROJECT_DIR}..."
mkdir -p "$(dirname "${PROJECT_DIR}")"
if [ -d "${PROJECT_DIR}" ]; then
    warn "Directory ${PROJECT_DIR} already exists, pulling latest..."
    cd "${PROJECT_DIR}" && git pull origin "${GIT_BRANCH}"
else
    git clone -b "${GIT_BRANCH}" "${GIT_REPO}" "${PROJECT_DIR}"
fi
cd "${PROJECT_DIR}"

# ---------- Step 5: Set up .env ----------
info "Setting up .env..."
if [ ! -f .env ]; then
    cp .env.example .env
fi

# Generate strong random passwords
DB_PASS=$(openssl rand -hex 16)
ADMIN_PASS=$(openssl rand -hex 12)

# Update .env with generated passwords
sed -i "s/CHANGE_ME_TO_A_STRONG_PASSWORD/${DB_PASS}/" .env
sed -i "s/CHANGE_ME_ADMIN_PASSWORD/${ADMIN_PASS}/" .env
sed -i "s/portal.yourcompany.com/${DOMAIN}/" .env

info "Passwords generated and saved to .env"

# ---------- Step 6: Update nginx config domain ----------
info "Updating nginx config for domain: ${DOMAIN}"
sed -i "s/portal.yourcompany.com/${DOMAIN}/g" nginx/odoo.conf

# ---------- Step 7: Set proxy_mode in odoo.conf ----------
info "Enabling proxy_mode for production..."
sed -i 's/^proxy_mode = False/proxy_mode = True/' config/odoo.conf

# ---------- Step 8: Set permissions ----------
info "Setting file permissions..."
chmod +x scripts/*.sh

# ---------- Step 9: Start services ----------
info "Starting Odoo (production mode)..."
docker compose -f docker-compose.prod.yml up -d

# ---------- Step 10: Wait for Odoo to be ready ----------
info "Waiting for Odoo to start (this may take 1-2 minutes)..."
for i in $(seq 1 30); do
    if docker compose -f docker-compose.prod.yml exec -T odoo curl -s http://localhost:8069/web/database/manager > /dev/null 2>&1; then
        info "Odoo is ready!"
        break
    fi
    if [ "$i" -eq 30 ]; then
        warn "Odoo may still be starting. Check: docker compose logs odoo"
    fi
    sleep 5
done

# ---------- Done ----------
echo ""
echo "============================================"
echo "  Deployment complete!"
echo "============================================"
echo ""
echo "  1. Odoo backend:  http://$(curl -s ifconfig.me):8069"
echo "  2. Admin password: ${ADMIN_PASS}"
echo "  3. DB password: ${DB_PASS}"
echo ""
echo "  Next steps:"
echo "  a) Point your domain DNS to this server's IP"
echo "  b) Run SSL certificate setup:"
echo "     docker compose -f docker-compose.prod.yml run --rm certbot certonly --webroot \\"
echo "       --webroot-path /var/www/certbot -d ${DOMAIN} --email your@email.com --agree-tos"
echo "  c) Restart nginx to pick up SSL:"
echo "     docker compose -f docker-compose.prod.yml restart nginx"
echo "  d) Open https://${DOMAIN} to create your database"
echo ""
echo "  To import demo data from local:"
echo "     ./scripts/backup.sh                    # on local machine"
echo "     scp backups/odoo_backup_*.dump root@SERVER:/opt/odoo/backups/"
echo "     ./scripts/restore.sh backups/odoo_backup_*.dump  # on server"
echo ""
echo "  Useful commands:"
echo "     docker compose -f docker-compose.prod.yml logs -f    # view logs"
echo "     docker compose -f docker-compose.prod.yml restart    # restart all"
echo "     docker compose -f docker-compose.prod.yml down       # stop all"
echo "============================================"
