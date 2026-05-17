from odoo import models, fields, api, logging

_logger = logging.getLogger(__name__)


class ProductViewHistory(models.Model):
    """Track which products each customer has viewed on the portal.

    Useful for analytics, recommendations, and understanding customer interests.
    """

    _name = "product.view.history"
    _description = "Product View History"
    _order = "view_date DESC"
    _rec_name = "product_id"

    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        required=True,
        index=True,
        ondelete="cascade",
    )
    product_id = fields.Many2one(
        "product.product",
        string="Product",
        required=True,
        index=True,
        ondelete="cascade",
    )
    view_date = fields.Datetime(
        string="View Date",
        default=fields.Datetime.now,
        required=True,
        index=True,
    )

    _sql_constraints = [
        # Allow multiple views but can add dedup constraint if needed
        (
            "partner_product_date",
            "CHECK (1=1)",
            "Constraint placeholder",
        ),
    ]
