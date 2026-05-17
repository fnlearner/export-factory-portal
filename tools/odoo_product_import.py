# =============================================================================
# Odoo Product Import Tool
# =============================================================================
# Converts Excel product data into Odoo-importable CSV files.
#
# Usage:
#   pip install -r requirements.txt
#   python odoo_product_import.py --input products.xlsx --output odoo_import/
#
# Expected Excel columns (first row = header):
#   Product Name | SKU | Category | Color | Size | Price | Cost | Stock | Image URL | Description
#
# Each row represents one product variant.
# Rows with the same "Product Name" will be grouped under one product template.
# =============================================================================

import argparse
import csv
import logging
import os
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Odoo CSV field names (must match Odoo's import format)
# ---------------------------------------------------------------------------
TEMPLATE_FIELDS = [
    "id",           # External ID (e.g. __import__.product_template_001)
    "name",         # Product name
    "list_price",   # Sale price (USD)
    "standard_price",  # Cost price
    "default_code", # Internal reference / SKU
    "categ_id",     # Product category (External ID)
    "type",         # "consu" (consumable) or "product" (stockable)
    "description_sale",  # Sale description
    "image_url_raw",  # Our custom field from product_image_url module
]

VARIANT_FIELDS = [
    "id",           # External ID (e.g. __import__.product_product_001_red_s)
    "product_tmpl_id",  # Reference to template (External ID)
    "default_code", # Variant SKU
    "price_extra",  # Price difference from template base price
]

STOCK_FIELDS = [
    "id",           # External ID (e.g. __import__.stock_quant_001)
    "product_id",   # Product variant (External ID)
    "location_id",  # WH/Stock (External ID)
    "inventory_quantity",  # Quantity on hand
]


def slugify(text: str) -> str:
    """Convert text to a safe slug for external IDs."""
    return (
        text.lower()
        .strip()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("-", "_")
        .replace(".", "_")
        .replace("(", "")
        .replace(")", "")
        .replace("+", "plus")
    )


def clean_price(value) -> float:
    """Clean and convert price value to float."""
    if pd.isna(value):
        return 0.0
    try:
        # Remove currency symbols and commas
        cleaned = str(value).replace("$", "").replace(",", "").replace(" ", "").strip()
        return round(float(cleaned), 2)
    except (ValueError, TypeError):
        return 0.0


def clean_int(value) -> int:
    """Clean and convert to integer."""
    if pd.isna(value):
        return 0
    try:
        return int(float(str(value).strip()))
    except (ValueError, TypeError):
        return 0


def clean_str(value) -> str:
    """Clean string value."""
    if pd.isna(value):
        return ""
    return str(value).strip()


def validate_excel(df: pd.DataFrame) -> list:
    """Validate the Excel data and return list of warnings."""
    warnings = []

    # Check required columns (case-insensitive)
    required = ["product name", "sku"]
    columns_lower = {c.lower(): c for c in df.columns}
    for req in required:
        if req not in columns_lower:
            warnings.append(f"Missing required column: '{req}'")

    if len(df) == 0:
        warnings.append("Excel file is empty — no data rows found.")

    # Check for duplicate SKUs
    sku_col = columns_lower.get("sku")
    if sku_col:
        duplicates = df[df[sku_col].duplicated(keep=False)][sku_col].unique()
        if len(duplicates) > 0:
            warnings.append(
                f"Found {len(duplicates)} duplicate SKU(s): {', '.join(str(d) for d in duplicates[:5])}"
            )

    return warnings


def convert_excel_to_csv(input_file: str, output_dir: str) -> str:
    """Main conversion logic."""
    logger.info("Reading Excel file: %s", input_file)

    # Read all sheets
    xls = pd.ExcelFile(input_file)
    if len(xls.sheet_names) > 1:
        logger.info("Found multiple sheets: %s — using the first one.", xls.sheet_names)

    df = pd.read_excel(input_file, sheet_name=0)

    # Validate
    warnings = validate_excel(df)
    for w in warnings:
        logger.warning("Validation: %s", w)

    if len(df) == 0:
        logger.error("No data to process. Exiting.")
        sys.exit(1)

    # Map columns (case-insensitive)
    col_map = {c.lower().strip(): c for c in df.columns}

    def get_col(name: str):
        """Get column name from the DataFrame, case-insensitive."""
        return col_map.get(name.lower().strip())

    # Prepare output directory
    os.makedirs(output_dir, exist_ok=True)

    # ---------------------------------------------------------------------------
    # Step 1: Group rows by product name to create templates
    # ---------------------------------------------------------------------------
    product_col = get_col("product name") or get_col("name") or df.columns[0]
    sku_col = get_col("sku") or get_col("default_code") or get_col("code")
    category_col = get_col("category") or get_col("categ_id")
    color_col = get_col("color")
    size_col = get_col("size")
    price_col = get_col("price") or get_col("list_price")
    cost_col = get_col("cost") or get_col("standard_price")
    stock_col = get_col("stock") or get_col("qty") or get_col("quantity")
    image_col = get_col("image url") or get_col("image_url") or get_col("image")
    desc_col = get_col("description") or get_col("desc")

    # Group by product name
    templates = defaultdict(list)
    for idx, row in df.iterrows():
        name = clean_str(row[product_col])
        if not name:
            logger.warning("Row %d: skipping — empty product name", idx + 2)
            continue
        templates[name].append(row)

    logger.info("Found %d unique products, %d total variants", len(templates), len(df))

    # ---------------------------------------------------------------------------
    # Step 2: Write product.template.csv
    # ---------------------------------------------------------------------------
    template_csv_path = os.path.join(output_dir, "product.template.csv")
    variant_csv_path = os.path.join(output_dir, "product.product.csv")
    stock_csv_path = os.path.join(output_dir, "stock.quant.csv")

    template_rows = []
    variant_rows = []
    stock_rows = []

    for tmpl_idx, (tmpl_name, rows) in enumerate(templates.items(), start=1):
        tmpl_ext_id = f"__import__.product_template_{tmpl_idx:04d}"
        tmpl_slug = slugify(tmpl_name)

        # Use the first row's data for template-level fields
        first_row = rows[0]

        base_price = clean_price(first_row[price_col]) if price_col else 0.0
        base_cost = clean_price(first_row[cost_col]) if cost_col else 0.0
        category = clean_str(first_row[category_col]) if category_col else ""
        description = clean_str(first_row[desc_col]) if desc_col else ""
        image_url = clean_str(first_row[image_col]) if image_col else ""
        sku = clean_str(first_row[sku_col]) if sku_col else ""

        # Determine category external ID
        if category:
            categ_ext_id = f"__import__.product_category_{slugify(category)}"
        else:
            categ_ext_id = ""  # Will use default

        template_rows.append({
            "id": tmpl_ext_id,
            "name": tmpl_name,
            "list_price": base_price,
            "standard_price": base_cost,
            "default_code": sku,
            "categ_id": categ_ext_id,
            "type": "product",
            "description_sale": description,
            "image_url_raw": image_url,
        })

        # ---------------------------------------------------------------------------
        # Step 3: Write variants (product.product)
        # ---------------------------------------------------------------------------
        for var_idx, row in enumerate(rows):
            color = clean_str(row[color_col]) if color_col else ""
            size = clean_str(row[size_col]) if size_col else ""
            var_sku = clean_str(row[sku_col]) if sku_col else ""
            var_price = clean_price(row[price_col]) if price_col else base_price
            price_extra = round(var_price - base_price, 2)
            qty = clean_int(row[stock_col]) if stock_col else 0
            var_image = clean_str(row[image_col]) if image_col else ""

            # Build variant external ID
            parts = [tmpl_slug]
            if color:
                parts.append(slugify(color))
            if size:
                parts.append(slugify(size))
            var_ext_id = f"__import__.product_product_{'_'.join(parts)}"
            if var_idx > 0:
                var_ext_id += f"_{var_idx}"

            variant_rows.append({
                "id": var_ext_id,
                "product_tmpl_id": tmpl_ext_id,
                "default_code": var_sku or f"{sku}-{color}-{size}".strip("-"),
                "price_extra": price_extra,
            })

            # Stock
            if qty > 0:
                stock_rows.append({
                    "id": f"__import__.stock_quant_{tmpl_idx:04d}_{var_idx}",
                    "product_id": var_ext_id,
                    "location_id": "__import__.stock_location_stock",
                    "inventory_quantity": qty,
                })

    # Write CSVs
    for path, rows, fields in [
        (template_csv_path, template_rows, TEMPLATE_FIELDS),
        (variant_csv_path, variant_rows, VARIANT_FIELDS),
        (stock_csv_path, stock_rows, STOCK_FIELDS),
    ]:
        with open(path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
        logger.info("Wrote %s (%d rows)", path, len(rows))

    # ---------------------------------------------------------------------------
    # Step 4: Write category CSV if needed
    # ---------------------------------------------------------------------------
    categories = set()
    if category_col:
        for row in df.iterrows():
            cat = clean_str(row[1][category_col])
            if cat:
                categories.add(cat)

    if categories:
        cat_csv_path = os.path.join(output_dir, "product.category.csv")
        with open(cat_csv_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "name", "parent_id"])
            for cat in sorted(categories):
                writer.writerow([
                    f"__import__.product_category_{slugify(cat)}",
                    cat,
                    "",  # No parent
                ])
        logger.info("Wrote %s (%d categories)", cat_csv_path, len(categories))

    # ---------------------------------------------------------------------------
    # Step 5: Write stock location reference
    # ---------------------------------------------------------------------------
    loc_csv_path = os.path.join(output_dir, "stock.location.csv")
    with open(loc_csv_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "name", "location_type"])
        writer.writerow(["__import__.stock_location_stock", "Physical Locations / Your Company / Stock", "internal"])
    logger.info("Wrote %s", loc_csv_path)

    # ---------------------------------------------------------------------------
    # Step 6: Write README with import instructions
    # ---------------------------------------------------------------------------
    readme_path = os.path.join(output_dir, "README.md")
    with open(readme_path, "w", encoding="utf-8") as f:
        f.write("# Odoo Product Import Guide\n\n")
        f.write("## Files\n\n")
        f.write(f"- `product.template.csv` — {len(template_rows)} product templates\n")
        f.write(f"- `product.product.csv` — {len(variant_rows)} product variants\n")
        if stock_rows:
            f.write(f"- `stock.quant.csv` — {len(stock_rows)} stock entries\n")
        if categories:
            f.write(f"- `product.category.csv` — {len(categories)} categories\n")
        f.write("- `stock.location.csv` — Stock location reference\n\n")
        f.write("## Import Order\n\n")
        f.write("1. **Categories** (if `product.category.csv` exists):\n")
        f.write("   - Settings → Technical → Sequences & Identifiers → External Identifiers\n")
        f.write("   - Or: Enable Developer Mode → Settings → Database → Import\n")
        f.write("   - Select model: `product.category`, upload CSV\n\n")
        f.write("2. **Product Templates**:\n")
        f.write("   - Settings → Technical → Products → Product Templates\n")
        f.write("   - Import → Select model `product.template` → Upload `product.template.csv`\n\n")
        f.write("3. **Product Variants**:\n")
        f.write("   - Settings → Technical → Products → Product Variants\n")
        f.write("   - Import → Select model `product.product` → Upload `product.product.csv`\n\n")
        if stock_rows:
            f.write("4. **Stock**:\n")
            f.write("   - Settings → Technical → Inventory → Stock Quant\n")
            f.write("   - Import → Select model `stock.quant` → Upload `stock.quant.csv`\n\n")
        f.write("## Notes\n\n")
        f.write("- The `image_url_raw` field requires the `product_image_url` custom module.\n")
        f.write("- Import files use UTF-8 with BOM for Excel compatibility.\n")
        f.write("- External IDs (`id` column) are prefixed with `__import__` for easy cleanup.\n")
    logger.info("Wrote %s", readme_path)

    # Summary
    summary = (
        f"\n"
        f"{'='*60}\n"
        f"  Import complete!\n"
        f"{'='*60}\n"
        f"  Products:     {len(template_rows)}\n"
        f"  Variants:     {len(variant_rows)}\n"
        f"  Stock entries: {len(stock_rows)}\n"
        f"  Categories:   {len(categories)}\n"
        f"  Output dir:   {os.path.abspath(output_dir)}\n"
        f"{'='*60}\n"
    )
    logger.info(summary)

    return os.path.abspath(output_dir)


def main():
    parser = argparse.ArgumentParser(
        description="Convert Excel product data to Odoo-importable CSV files.",
    )
    parser.add_argument(
        "--input", "-i",
        required=True,
        help="Path to input Excel file (.xlsx)",
    )
    parser.add_argument(
        "--output", "-o",
        default="odoo_import",
        help="Output directory for CSV files (default: ./odoo_import)",
    )
    args = parser.parse_args()

    if not os.path.exists(args.input):
        logger.error("Input file not found: %s", args.input)
        sys.exit(1)

    convert_excel_to_csv(args.input, args.output)


if __name__ == "__main__":
    main()
