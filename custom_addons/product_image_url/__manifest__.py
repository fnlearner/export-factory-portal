{
    "name": "Product Image URL (OSS)",
    "version": "18.0.1.0.0",
    "category": "Sales/Product",
    "summary": "Support external image URLs (e.g. Alibaba Cloud OSS) for product images",
    "description": """
        This module adds an `image_url` field to product templates and variants,
        allowing you to reference product images stored on external services
        (Alibaba Cloud OSS, Tencent Cloud COS, AWS S3, etc.) instead of
        uploading them into Odoo's binary fields.

        Benefits:
        - Saves Odoo server disk space
        - Leverages CDN acceleration for fast image loading globally
        - Simplifies product data migration (just change URLs)
    """,
    "author": "Export Factory",
    "website": "https://www.yourcompany.com",
    "license": "LGPL-3",
    "depends": ["product", "website_sale"],
    "data": [
        "views/product_template_form_view.xml",
        "views/website_sale_templates.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
