
from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from .models import (
    Category,
    Customer,
    Product,
    Sale,
    SaleItem,
    StockMovement,
)


class CategoryAPITests(APITestCase):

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


class ProductAPITests(APITestCase):

    def setUp(self):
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


class StockMovementAPITests(APITestCase):

    def setUp(self):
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


class SaleAPITests(APITestCase):

    def setUp(self):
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
