from odoo import http
from odoo.http import request, content_disposition
from odoo.addons.portal.controllers.portal import CustomerPortal


class CustomPortal(CustomerPortal):
    """Extended customer portal with B2B-specific routes."""

    _ ITEMS_PER_PAGE = 20

    def _prepare_home_portal_values(self, counters):
        """Extend the portal home with custom counters."""
        values = super()._prepare_home_portal_values(counters)
        partner = request.env.user.partner_id

        if "invoice_count" in counters:
            invoices = request.env["account.move"].search_count(
                [
                    ("partner_id", "=", partner.id),
                    ("move_type", "=", "out_invoice"),
                ]
            )
            values["invoice_count"] = invoices

        if "order_count" in counters:
            orders = request.env["sale.order"].search_count(
                [
                    ("partner_id", "=", partner.id),
                ]
            )
            values["order_count"] = orders

        return values

    # ------------------------------------------------------------------
    # Account Statement
    # ------------------------------------------------------------------
    @http.route(
        ["/my/statement"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_my_statement(self, **kwargs):
        """Account statement page — shows all invoices with payment status."""
        partner = request.env.user.partner_id

        # Get all customer invoices
        invoices = (
            request.env["account.move"]
            .search(
                [
                    ("partner_id", "=", partner.id),
                    ("move_type", "in", ("out_invoice", "out_refund")),
                ],
                order="invoice_date DESC, id DESC",
            )
        )

        # Calculate summary
        total_invoiced = sum(inv.amount_total for inv in invoices if inv.move_type == "out_invoice")
        total_paid = sum(
            inv.amount_total
            for inv in invoices
            if inv.move_type == "out_invoice" and inv.payment_state == "paid"
        )
        total_outstanding = total_invoiced - total_paid

        values = {
            "invoices": invoices,
            "total_invoiced": total_invoiced,
            "total_paid": total_paid,
            "total_outstanding": total_outstanding,
            "page_name": "statement",
        }
        return request.render("custom_portal.portal_my_statement", values)

    # ------------------------------------------------------------------
    # Order History with Filters
    # ------------------------------------------------------------------
    @http.route(
        ["/my/orders"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_my_orders(self, **kwargs):
        """Order history page with optional date/status filters."""
        partner = request.env.user.partner_id

        # Build search domain — customer can only see their own orders
        domain = [("partner_id", "=", partner.id)]

        # Apply filters from query params
        status_filter = kwargs.get("status")
        if status_filter:
            domain.append(("state", "=", status_filter))

        date_from = kwargs.get("date_from")
        if date_from:
            domain.append(("date_order", ">=", date_from))

        date_to = kwargs.get("date_to")
        if date_to:
            domain.append(("date_order", "<=", date_to + " 23:59:59"))

        orders = (
            request.env["sale.order"]
            .search(domain, order="date_order DESC, id DESC")
        )

        values = {
            "orders": orders,
            "page_name": "orders",
            "status_filter": status_filter,
            "date_from": date_from,
            "date_to": date_to,
            # Available status options for filter dropdown
            "status_options": [
                ("draft", "Quotation"),
                ("sent", "Quotation Sent"),
                ("sale", "Sales Order"),
                ("done", "Locked"),
                ("cancel", "Cancelled"),
            ],
        }
        return request.render("custom_portal.portal_my_orders", values)

    # ------------------------------------------------------------------
    # Invoice PDF Download
    # ------------------------------------------------------------------
    @http.route(
        ["/my/invoices/<int:invoice_id>/download"],
        type="http",
        auth="user",
        website=True,
    )
    def portal_invoice_download(self, invoice_id, **kwargs):
        """Download invoice as PDF — with access control."""
        partner = request.env.user.partner_id
        invoice = request.env["account.move"].browse(invoice_id)

        # Security: only allow downloading own invoices
        if not invoice.exists() or invoice.partner_id != partner:
            return request.not_found()

        if not invoice.move_type.startswith("out_"):
            return request.not_found()

        pdf_content, _ = request.env["ir.actions.report"]._render_qweb_pdf(
            "account.report_invoice",
            invoice.ids,
        )

        filename = f"{invoice.name.replace('/', '_')}.pdf"
        return request.make_response(
            pdf_content,
            headers=[
                ("Content-Type", "application/pdf"),
                ("Content-Disposition", content_disposition(filename)),
            ],
        )
