# =============================================================================
# Odoo Portal Performance Test — Locust
# =============================================================================
# Simulates B2B customer browsing behavior.
#
# Usage:
#   pip install locust
#   locust -f performance_test.py --host=http://localhost:8069
#   Then open http://localhost:8089 to configure the test.
# =============================================================================

from locust import HttpUser, task, between


class B2BCustomerUser(HttpUser):
    """Simulates a B2B customer browsing and ordering on the portal."""

    wait_time = between(1, 5)

    def on_start(self):
        """Login as a portal user before performing tasks."""
        # Note: For a full login test, configure credentials in environment
        # or use a pre-authenticated session token.
        self.client.get("/")

    @task(3)
    def browse_shop(self):
        """Browse the product catalog — most common action."""
        self.client.get("/shop")

    @task(2)
    def browse_products_page(self):
        """Browse paginated product listing."""
        for page in range(0, 3):
            self.client.get(f"/shop/page/{page}")

    @task(2)
    def view_product_detail(self):
        """View a specific product detail page."""
        self.client.get("/shop/product/product-1")

    @task(1)
    def search_products(self):
        """Search for products."""
        self.client.get("/shop/search?search=shirt")

    @task(1)
    def view_category(self):
        """Browse a product category."""
        self.client.get("/shop/category/electronics-1")

    @task(1)
    def add_to_cart(self):
        """Add a product to cart (simulated)."""
        self.client.post("/shop/cart/update_json", data={
            "product_id": "1",
            "add_qty": "1",
        })

    @task(1)
    def view_cart(self):
        """View shopping cart."""
        self.client.get("/shop/cart")

    @task(1)
    def view_portal_home(self):
        """View customer portal home page."""
        self.client.get("/my/home")


class AdminUser(HttpUser):
    """Simulates an admin user managing the backend (lower weight)."""

    wait_time = between(3, 10)
    weight = 1  # 1 admin for every 10 customers

    def on_start(self):
        self.client.get("/web/login")

    @task(1)
    def view_product_list(self):
        """Admin browsing products list."""
        self.client.get("/web#model=product.template&view_type=list")
