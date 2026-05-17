# Export Factory — Overseas Customer Self-Service Portal

> B2B e-commerce portal for export factory overseas customers. Built on **Odoo 18 Community** + **Neon PostgreSQL** + **Docker**.

## Architecture

```
┌─────────────────────────────────────────────┐
│         Overseas Customers (Browser)        │
└──────────────────┬──────────────────────────┘
                   │ HTTPS
┌──────────────────▼──────────────────────────┐
│  Nginx (reverse proxy + SSL termination)    │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│  Odoo 18 Community (Docker)                 │
│  ├── Website (English portal)               │
│  ├── eCommerce (self-service ordering)      │
│  ├── Inventory (real-time stock query)      │
│  ├── Sales (order management)               │
│  ├── Accounting (invoicing & statements)    │
│  ├── product_image_url (custom module)      │
│  └── custom_portal (custom module)          │
└──────────────────┬──────────────────────────┘
                   │
┌──────────────────▼──────────────────────────┐
│  Neon PostgreSQL (cloud)                    │
│  OR local PostgreSQL (development)          │
└─────────────────────────────────────────────┘

External: PayPal | Stripe | OSS (product images) | DHL/FedEx (optional)
```

## Quick Start (Development)

### Prerequisites

- Docker Desktop (macOS) or Docker Engine + Docker Compose (Linux)
- 4GB+ RAM allocated to Docker
- Neon project (or use local PostgreSQL for dev)

### 1. Setup

```bash
cd ~/Desktop/export-factory-portal
./scripts/setup.sh
```

### 2. Configure Environment

```bash
# For local development: just update DB_PASSWORD and ODOO_MASTER_PASSWORD
# For Neon: run the guided setup script
vim .env              # or
./scripts/neon_setup.sh
```

### 3a. Start with Local PostgreSQL (development)

```bash
docker compose up -d
```

### 3b. Start with Neon (cloud database)

```bash
docker compose -f docker-compose.yml -f docker-compose.neon.yml up -d
```

### 4. Initialize Odoo

1. Open http://localhost:8069
2. Create a new database (local: name `export_factory`, Neon: select `neondb`)
3. Set admin master password
4. Select **English** as language
5. Check the demo data box (optional, for testing)

### 5. Install Modules

After database creation, install these apps in order:

| Order | Module | Source | Purpose |
|-------|--------|--------|---------|
| 1 | Sales | Built-in | Sales order management |
| 2 | Inventory | Built-in | Stock tracking |
| 3 | Invoicing | Built-in | Invoice & payment tracking |
| 4 | Website | Built-in | Website framework |
| 5 | eCommerce | Built-in | Online shop, cart, checkout |
| 6 | PayPal | Built-in | PayPal payment provider |
| 7 | Stripe | Built-in | Stripe payment provider |
| 8 | **Product Image URL** | Custom | External OSS image support |
| 9 | **Customer Portal** | Custom | Enhanced B2B portal |

**To install custom modules:**

1. Enable Developer Mode: `Settings → Scroll to bottom → Activate the developer mode`
2. Update Apps List: `Apps → Update Apps List`
3. Search and install "Product Image URL" and "Export Factory Customer Portal"

### 6. Configure Portal

After installing modules:

1. **Configure company info**: `Settings → Companies → Update`
2. **Configure currencies**: `Settings → Invoicing → Currencies`
3. **Configure payment providers**: `Accounting → Configuration → Payment Providers`
4. **Configure email**: `Settings → General Settings → Email`
5. **Configure website theme**: `Website → Settings → Choose Theme`

## Custom Modules

### product_image_url

Allows referencing product images stored on external CDN/OSS instead of uploading to Odoo.

**Features:**
- `image_url_raw` field on product templates and variants
- Website automatically uses external URL when set, falls back to uploaded image
- Optional "Download Image from URL" button to cache image locally
- Supports Alibaba Cloud OSS, Tencent COS, AWS S3, any public URL

### custom_portal

Enhanced B2B customer portal for export factory operations.

**Features:**
- Account statement page (`/my/statement`) — invoice summary with payment status
- Order history with filtering by status and date range (`/my/orders`)
- Invoice PDF download with access control (`/my/invoices/<id>/download`)
- Product view history tracking (for analytics)
- Portal security rules — customers only see their own data

## Product Data Import

### 1. Prepare Excel

Your Excel file should have these columns:

| Product Name | SKU | Category | Color | Size | Price | Cost | Stock | Image URL | Description |
|-------------|-----|----------|-------|------|-------|------|-------|-----------|-------------|

Each row = one variant. Rows with the same "Product Name" are grouped under one product template.

### 2. Convert to Odoo CSV

```bash
cd tools
pip install -r requirements.txt
python odoo_product_import.py --input products.xlsx --output ../odoo_import/
```

This generates:
- `product.template.csv` — Product templates
- `product.product.csv` — Product variants
- `product.category.csv` — Product categories (if used)
- `stock.quant.csv` — Stock quantities (if used)
- `README.md` — Import instructions

### 3. Import into Odoo

1. Enable Developer Mode
2. Import order: **Categories → Templates → Variants → Stock**
3. For each file: `Settings → Technical → [Model] → Import Records`

## Production Deployment

### 1. Prepare Server

```bash
# On the production server (Ubuntu 22.04)
ssh root@your-server-ip
apt update && apt install docker.io docker-compose-v2 -y
```

### 2. Upload Project

```bash
scp -r export-factory-portal/ root@your-server-ip:/opt/odoo/
```

### 3. Configure Production

```bash
cd /opt/odoo
cp .env.example .env
vim .env  # Update ALL passwords, domain, SMTP, payment keys
```

### 4. Update Nginx Config

Edit `nginx/odoo.conf` — replace `portal.yourcompany.com` with your actual domain.

### 5. Start Production Stack

```bash
# Local PostgreSQL
docker compose -f docker-compose.prod.yml up -d

# With Neon
docker compose -f docker-compose.prod.yml -f docker-compose.neon-prod.yml up -d
```

### 6. Configure SSL (Let's Encrypt)

```bash
# First, temporarily comment out the SSL server block in nginx/odoo.conf
# Then:
docker compose -f docker-compose.prod.yml exec nginx certbot certonly \
    --webroot --webroot-path=/var/www/certbot \
    -d portal.yourcompany.com

# Uncomment the SSL server block and restart
docker compose -f docker-compose.prod.yml restart nginx
```

## Maintenance

### Backup

```bash
# Auto-detects Neon vs local from .env
./scripts/backup.sh

# Force Neon backup
./scripts/backup.sh --neon

# Force local backup
./scripts/backup.sh --local

# Automatic daily backup (cron)
crontab -e
# Add: 0 2 * * * /opt/odoo/scripts/backup.sh >> /var/log/odoo-backup.log 2>&1
```

### Restore

```bash
./scripts/restore.sh ./backups/export_factory_20260517_020000.sql
```

### Performance Test

```bash
cd tools
pip install locust
locust -f performance_test.py --host=http://localhost:8069
# Open http://localhost:8089 to configure test parameters
```

### Useful Odoo CLI Commands

```bash
# View logs
docker logs -f odoo

# Update a module
docker exec odoo odoo -d export_factory -u website_sale

# Enter Odoo shell
docker exec -it odoo odoo shell -d export_factory

# Enter PostgreSQL
docker exec -it odoo-db psql -U odoo -d export_factory

# Restart
docker compose restart odoo
```

## Project Structure

```
export-factory-portal/
├── docker-compose.yml          # Development (local PostgreSQL)
├── docker-compose.prod.yml     # Production (local PostgreSQL)
├── docker-compose.neon.yml     # Development + Neon override
├── docker-compose.neon-prod.yml # Production + Neon override
├── .env                        # Environment variables (git-ignored)
├── .env.example                # Environment template
├── .gitignore
├── config/
│   └── odoo.conf               # Odoo server configuration
├── custom_addons/
│   ├── product_image_url/      # Custom module: external image URLs
│   │   ├── __init__.py
│   │   ├── __manifest__.py
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── product_template.py
│   │   └── views/
│   │       ├── product_template_form_view.xml
│   │       └── website_sale_templates.xml
│   └── custom_portal/          # Custom module: enhanced B2B portal
│       ├── __init__.py
│       ├── __manifest__.py
│       ├── controllers/
│       │   ├── __init__.py
│       │   └── portal.py
│       ├── models/
│       │   ├── __init__.py
│       │   └── product_view_history.py
│       ├── security/
│       │   └── portal_security.xml
│       └── views/
│           └── portal_templates.xml
├── nginx/
│   └── odoo.conf               # Nginx reverse proxy config
├── scripts/
│   ├── setup.sh                # Initial project setup
│   ├── neon_setup.sh           # Neon database guided setup
│   ├── backup.sh               # Database & filestore backup
│   └── restore.sh              # Database restore
└── tools/
    ├── odoo_product_import.py  # Excel → Odoo CSV converter
    ├── performance_test.py     # Locust load testing
    └── requirements.txt        # Python dependencies
```

## Cost Estimate (First Year)

| Item | Cost |
|------|------|
| Odoo Community License | Free |
| Neon PostgreSQL | Free tier (0.5 GB) or ~$19/mo |
| Cloud Server (2C4G, 40GB SSD) | ¥3,000-6,000/yr |
| Domain (.com) | ¥100/yr |
| SSL Certificate (Let's Encrypt) | Free |
| **Total** | **¥3,100-6,100/yr** (with Neon free tier) |

## License

This project uses the LGPL-3 license (same as Odoo Community).
