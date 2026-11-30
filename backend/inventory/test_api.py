
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    Category,
    Customer,
    Product,
    Sale,
    StockMovement,
)

User = get_user_model()


# ==========================================================
# AUTHENTICATED TEST BASE CLASSES
# ==========================================================

class AdminAuthenticatedAPITestCase(APITestCase):

    def setUp(self):
        super().setUp()

        self.admin_group, _ = Group.objects.get_or_create(
            name="Admin"
        )

        self.user = User.objects.create_user(
            username="testadmin",
            password="TestPassword123!"
        )

        self.user.groups.add(self.admin_group)
        self.client.force_authenticate(user=self.user)


class StaffAuthenticatedAPITestCase(APITestCase):

    def setUp(self):
        super().setUp()

        self.staff_group, _ = Group.objects.get_or_create(
            name="Staff"
        )

        self.user = User.objects.create_user(
            username="teststaff",
            password="TestPassword123!"
        )

        self.user.groups.add(self.staff_group)
        self.client.force_authenticate(user=self.user)


# ==========================================================
# ADMIN API TESTS
# ==========================================================

class CategoryAPITests(AdminAuthenticatedAPITestCase):

    def test_create_category(self):
        response = self.client.post(
            "/api/categories/",
            {
                "name": "Beverages",
                "description": "Drinks and beverages",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Category.objects.filter(name="Beverages").exists()
        )

    def test_list_categories(self):
        Category.objects.create(name="Snacks")

        response = self.client.get("/api/categories/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)


class ProductAPITests(AdminAuthenticatedAPITestCase):

    def setUp(self):
        super().setUp()

        self.category = Category.objects.create(name="Electronics")

        self.product = Product.objects.create(
            sku="TEST-001",
            name="Test Product",
            category=self.category,
            purchase_price=Decimal("100.00"),
            selling_price=Decimal("150.00"),
            quantity=10,
            reorder_level=2,
        )

    def test_list_products(self):
        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_product_quantity_cannot_be_updated_directly(self):
        response = self.client.patch(
            f"/api/products/{self.product.id}/",
            {"quantity": 999},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)


class StockMovementAPITests(AdminAuthenticatedAPITestCase):

    def setUp(self):
        super().setUp()

        self.category = Category.objects.create(name="Groceries")

        self.product = Product.objects.create(
            sku="STOCK-001",
            name="Rice Bag",
            category=self.category,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("600.00"),
            quantity=10,
            reorder_level=2,
        )

    def test_stock_in_increases_quantity(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "IN",
                "quantity": 5,
                "note": "New stock received",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 15)

        self.assertEqual(StockMovement.objects.count(), 1)

    def test_stock_out_decreases_quantity(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "OUT",
                "quantity": 3,
                "note": "Manual stock removal",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 7)

    def test_stock_out_cannot_exceed_available_quantity(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "OUT",
                "quantity": 20,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_invalid_movement_type_is_rejected(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "ADJUSTMENT",
                "quantity": 5,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class SaleAPITests(AdminAuthenticatedAPITestCase):

    def setUp(self):
        super().setUp()

        self.category = Category.objects.create(name="Stationery")

        self.product = Product.objects.create(
            sku="SALE-001",
            name="Notebook",
            category=self.category,
            purchase_price=Decimal("50.00"),
            selling_price=Decimal("75.00"),
            quantity=10,
            reorder_level=2,
        )

        self.customer = Customer.objects.create(
            name="Test Customer",
            phone="9876543210",
        )

    def test_create_sale_deducts_stock(self):
        response = self.client.post(
            "/api/sales/",
            {
                "customer_id": self.customer.id,
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 3,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 7)

        sale = Sale.objects.get(pk=response.data["id"])

        self.assertEqual(sale.customer, self.customer)
        self.assertEqual(sale.total_amount, Decimal("225.00"))
        self.assertEqual(sale.items.count(), 1)

        self.assertEqual(
            StockMovement.objects.filter(
                sale=sale,
                movement_type="OUT",
            ).count(),
            1,
        )

    def test_sale_cannot_exceed_available_stock(self):
        response = self.client.post(
            "/api/sales/",
            {
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 20,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)
        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)

    def test_duplicate_products_in_sale_are_rejected(self):
        response = self.client.post(
            "/api/sales/",
            {
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 2,
                    },
                    {
                        "product_id": self.product.id,
                        "quantity": 3,
                    },
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)
        self.assertEqual(Sale.objects.count(), 0)

    def test_cancel_sale_restores_stock(self):
        sale = self.client.post(
            "/api/sales/",
            {
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 4,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(sale.status_code, status.HTTP_201_CREATED)

        sale_id = sale.data["id"]

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 6)

        response = self.client.post(
            f"/api/sales/{sale_id}/cancel/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "CANCELLED")

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)

    def test_sale_cannot_be_cancelled_twice(self):
        sale = self.client.post(
            "/api/sales/",
            {
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 2,
                    }
                ],
            },
            format="json",
        )

        sale_id = sale.data["id"]

        first_cancel = self.client.post(
            f"/api/sales/{sale_id}/cancel/",
            {},
            format="json",
        )

        self.assertEqual(first_cancel.status_code, status.HTTP_200_OK)

        second_cancel = self.client.post(
            f"/api/sales/{sale_id}/cancel/",
            {},
            format="json",
        )

        self.assertEqual(
            second_cancel.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)

        self.assertEqual(
            StockMovement.objects.filter(
                sale_id=sale_id,
                movement_type="IN",
            ).count(),
            1,
        )


# ==========================================================
# STAFF PERMISSION TESTS
# ==========================================================

class StaffPermissionAPITests(StaffAuthenticatedAPITestCase):

    def setUp(self):
        super().setUp()

        self.category = Category.objects.create(
            name="Staff Test Category"
        )

        self.product = Product.objects.create(
            sku="STAFF-001",
            name="Staff Test Product",
            category=self.category,
            purchase_price=Decimal("50.00"),
            selling_price=Decimal("75.00"),
            quantity=10,
            reorder_level=2,
        )

        self.customer = Customer.objects.create(
            name="Staff Test Customer",
            phone="9876543210",
        )

    # ------------------------------------------------------
    # READ ACCESS
    # ------------------------------------------------------

    def test_staff_can_view_categories(self):
        response = self.client.get("/api/categories/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_staff_can_view_products(self):
        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_staff_can_view_customers(self):
        response = self.client.get("/api/customers/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_staff_can_view_sales(self):
        response = self.client.get("/api/sales/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_staff_can_view_stock_movements(self):
        response = self.client.get("/api/stock-movements/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    # ------------------------------------------------------
    # RESTRICTED INVENTORY AND CUSTOMER OPERATIONS
    # ------------------------------------------------------

    def test_staff_cannot_create_category(self):
        response = self.client.post(
            "/api/categories/",
            {"name": "Restricted Category"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_create_supplier(self):
        response = self.client.post(
            "/api/suppliers/",
            {"name": "Restricted Supplier"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_create_product(self):
        response = self.client.post(
            "/api/products/",
            {
                "sku": "RESTRICTED-001",
                "name": "Restricted Product",
                "category": self.category.id,
                "purchase_price": "10.00",
                "selling_price": "15.00",
                "quantity": 5,
                "reorder_level": 1,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_update_product(self):
        response = self.client.patch(
            f"/api/products/{self.product.id}/",
            {"name": "Modified Product"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_delete_product(self):
        response = self.client.delete(
            f"/api/products/{self.product.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_create_customer(self):
        response = self.client.post(
            "/api/customers/",
            {
                "name": "Restricted Customer",
                "phone": "9999999999",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_update_customer(self):
        response = self.client.patch(
            f"/api/customers/{self.customer.id}/",
            {"name": "Modified Customer"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_cannot_delete_customer(self):
        response = self.client.delete(
            f"/api/customers/{self.customer.id}/"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    # ------------------------------------------------------
    # ALLOWED SALES OPERATIONS
    # ------------------------------------------------------

    def test_staff_can_create_sale(self):
        response = self.client.post(
            "/api/sales/",
            {
                "customer_id": self.customer.id,
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 2,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 8)

    def test_staff_can_cancel_sale(self):
        sale = self.client.post(
            "/api/sales/",
            {
                "items": [
                    {
                        "product_id": self.product.id,
                        "quantity": 2,
                    }
                ],
            },
            format="json",
        )

        self.assertEqual(sale.status_code, status.HTTP_201_CREATED)

        response = self.client.post(
            f"/api/sales/{sale.data['id']}/cancel/",
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "CANCELLED")

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)

    # ------------------------------------------------------
    # ALLOWED STOCK OPERATIONS
    # ------------------------------------------------------

    def test_staff_can_record_stock_in(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "IN",
                "quantity": 5,
                "note": "Staff stock receipt",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 15)

    def test_staff_can_record_stock_out(self):
        response = self.client.post(
            "/api/stock-movements/",
            {
                "product_id": self.product.id,
                "movement_type": "OUT",
                "quantity": 3,
                "note": "Staff stock removal",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 7)
