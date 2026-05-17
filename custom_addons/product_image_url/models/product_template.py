from odoo import models, fields, api
import requests
import base64
import logging

_logger = logging.getLogger(__name__)


class ProductTemplate(models.Model):
    """Extend product.template with external image URL support."""

    _inherit = "product.template"

    image_url = fields.Char(
        string="Image URL (OSS)",
        help="External image URL (e.g. Alibaba Cloud OSS, Tencent COS). "
             "If set, this URL will be used on the website instead of the "
             "uploaded image.",
        compute="_compute_image_url",
        inverse="_inverse_image_url",
        store=False,
    )

    image_url_raw = fields.Char(
        string="Image URL",
        help="External image URL for product main image.",
        groups="base.group_user",
    )

    @api.depends("image_url_raw")
    def _compute_image_url(self):
        for record in self:
            record.image_url = record.image_url_raw

    def _inverse_image_url(self):
        for record in self:
            record.image_url_raw = record.image_url

    @api.onchange("image_url_raw")
    def _onchange_image_url_raw(self):
        """Optionally download the external image into Odoo's image_1920 field."""
        if not self.env.context.get("skip_image_download"):
            self._download_image_from_url()

    def action_download_image(self):
        """Manual action: download image from URL and save to image_1920."""
        self.with_context(skip_image_download=False)._download_image_from_url()
        return True

    def _download_image_from_url(self):
        """Download image from external URL and save to Odoo binary field."""
        for record in self:
            if not record.image_url_raw:
                continue
            try:
                response = requests.get(
                    record.image_url_raw,
                    timeout=15,
                    headers={"User-Agent": "OdooImageFetcher/1.0"},
                )
                if response.status_code == 200:
                    content_type = response.headers.get("Content-Type", "")
                    if content_type.startswith("image/"):
                        record.image_1920 = base64.b64encode(response.content)
                        _logger.info(
                            "Downloaded image for product '%s' from %s",
                            record.name,
                            record.image_url_raw,
                        )
                    else:
                        _logger.warning(
                            "URL does not point to an image (Content-Type: %s) "
                            "for product '%s'",
                            content_type,
                            record.name,
                        )
            except requests.RequestException as e:
                _logger.warning(
                    "Failed to download image for product '%s' from %s: %s",
                    record.name,
                    record.image_url_raw,
                    str(e),
                )


class ProductProduct(models.Model):
    """Extend product.product with variant-level image URL support."""

    _inherit = "product.product"

    image_url = fields.Char(
        string="Variant Image URL (OSS)",
        help="External image URL for this specific variant.",
        compute="_compute_image_url",
        inverse="_inverse_image_url",
        store=False,
    )

    image_url_raw = fields.Char(
        string="Variant Image URL",
        help="External image URL for this product variant.",
        groups="base.group_user",
    )

    @api.depends("image_url_raw")
    def _compute_image_url(self):
        for record in self:
            record.image_url = record.image_url_raw

    def _inverse_image_url(self):
        for record in self:
            record.image_url_raw = record.image_url

    @api.onchange("image_url_raw")
    def _onchange_image_url_raw(self):
        """Download variant image from URL."""
        if not self.env.context.get("skip_image_download"):
            self._download_variant_image()

    def action_download_image(self):
        """Manual action: download variant image from URL."""
        self.with_context(skip_image_download=False)._download_variant_image()
        return True

    def _download_variant_image(self):
        """Download image from external URL for this variant."""
        for record in self:
            if not record.image_url_raw:
                continue
            try:
                response = requests.get(
                    record.image_url_raw,
                    timeout=15,
                    headers={"User-Agent": "OdooImageFetcher/1.0"},
                )
                if response.status_code == 200:
                    content_type = response.headers.get("Content-Type", "")
                    if content_type.startswith("image/"):
                        record.image_1920 = base64.b64encode(response.content)
                        _logger.info(
                            "Downloaded variant image for '%s' from %s",
                            record.display_name,
                            record.image_url_raw,
                        )
            except requests.RequestException as e:
                _logger.warning(
                    "Failed to download variant image for '%s': %s",
                    record.display_name,
                    str(e),
                )
