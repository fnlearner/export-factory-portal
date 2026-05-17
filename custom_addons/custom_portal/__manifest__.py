{
    "name": "Export Factory Customer Portal",
    "version": "18.0.1.0.0",
    "category": "Website/Portal",
    "summary": "Enhanced B2B customer portal for export factory — orders, invoices, statements",
    "description": """
        Enhanced customer portal for export factory B2B operations.

        Features:
        - Account statement page (invoice summary with payment status)
        - Invoice PDF download
        - Order history with filtering
        - Low-stock product alerts on shop pages
        - Customer-specific pricing support
        - Portal record rules (customers only see their own data)
    """,
    "author": "Export Factory",
    "website": "https://www.yourcompany.com",
    "license": "LGPL-3",
    "depends": ["portal_sale", "sale", "account", "stock"],
    "data": [
        "security/portal_security.xml",
        "views/portal_templates.xml",
    ],
    "installable": True,
    "application": True,
    "auto_install": False,
}
