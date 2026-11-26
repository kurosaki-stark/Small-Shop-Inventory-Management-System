from decimal import Decimal
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import TestCase

from .models import (
    Category,
    Product,
    Sale,
    SaleItem,
    StockMovement,
)
from .sales_service import create_sale, cancel_sale
from .services import record_stock_movement


class SalesServiceTests(TestCase):

    def setUp(self):
        self.category = Category.objects.create(
            name="Electronics",
            description="Electronic products",
        )

        self.product1 = Product.objects.create(
            sku="ELEC001",
            name="Keyboard",
            category=self.category,
            purchase_price=Decimal("500.00"),
            selling_price=Decimal("750.00"),
            quantity=20,
        )

        self.product2 = Product.objects.create(
            sku="ELEC002",
            name="Mouse",
            category=self.category,
            purchase_price=Decimal("200.00"),
            selling_price=Decimal("350.00"),
            quantity=15,
        )

    def test_create_sale_with_multiple_products(self):
        sale = create_sale(
            items=[
                {"product_id": self.product1.pk, "quantity": 2},
                {"product_id": self.product2.pk, "quantity": 3},
            ]
        )

        self.product1.refresh_from_db()
        self.product2.refresh_from_db()

        self.assertEqual(sale.total_amount, Decimal("2550.00"))
        self.assertEqual(self.product1.quantity, 18)
        self.assertEqual(self.product2.quantity, 12)
        self.assertEqual(sale.items.count(), 2)

        self.assertEqual(
            sale.status,
            Sale.Status.COMPLETED,
        )

        self.assertEqual(
            sale.stock_movements.count(),
            2,
        )

    def test_sale_uses_product_selling_price(self):
        sale = create_sale(
            items=[
                {"product_id": self.product1.pk, "quantity": 2},
            ]
        )

        sale_item = sale.items.get()

        self.assertEqual(
            sale_item.unit_price,
            Decimal("750.00"),
        )

        self.assertEqual(
            sale_item.subtotal,
            Decimal("1500.00"),
        )

    def test_insufficient_stock_rejects_sale(self):
        with self.assertRaises(ValidationError):
            create_sale(
                items=[
                    {"product_id": self.product1.pk, "quantity": 100},
                ]
            )

        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(SaleItem.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)

        self.product1.refresh_from_db()
        self.assertEqual(self.product1.quantity, 20)

    def test_empty_cart_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(items=[])

        self.assertEqual(Sale.objects.count(), 0)

    def test_non_dictionary_cart_item_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(items=["invalid item"])

    def test_invalid_product_id_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(
                items=[
                    {"product_id": "invalid", "quantity": 1},
                ]
            )

    def test_nonexistent_product_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(
                items=[
                    {"product_id": 99999, "quantity": 1},
                ]
            )

    def test_invalid_quantity_is_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(
                items=[
                    {"product_id": self.product1.pk, "quantity": 0},
                ]
            )

    def test_duplicate_products_are_rejected(self):
        with self.assertRaises(ValidationError):
            create_sale(
                items=[
                    {"product_id": self.product1.pk, "quantity": 1},
                    {"product_id": self.product1.pk, "quantity": 2},
                ]
            )

        self.assertEqual(Sale.objects.count(), 0)

    def test_cancel_sale_restores_stock(self):
        sale = create_sale(
            items=[
                {"product_id": self.product1.pk, "quantity": 4},
            ]
        )

        self.product1.refresh_from_db()
        self.assertEqual(self.product1.quantity, 16)

        cancel_sale(sale_id=sale.pk)

        self.product1.refresh_from_db()
        sale.refresh_from_db()

        self.assertEqual(self.product1.quantity, 20)
        self.assertEqual(sale.status, Sale.Status.CANCELLED)

        self.assertEqual(
            sale.stock_movements.filter(
                movement_type=StockMovement.MovementType.STOCK_IN
            ).count(),
            1,
        )

    def test_cancel_sale_twice_is_rejected(self):
        sale = create_sale(
            items=[
                {"product_id": self.product1.pk, "quantity": 2},
            ]
        )

        cancel_sale(sale_id=sale.pk)

        with self.assertRaises(ValidationError):
            cancel_sale(sale_id=sale.pk)

        self.product1.refresh_from_db()
        self.assertEqual(self.product1.quantity, 20)

        self.assertEqual(
            sale.stock_movements.filter(
                movement_type=StockMovement.MovementType.STOCK_IN
            ).count(),
            1,
        )

    def test_failed_sale_rolls_back_all_changes(self):
        original_call = record_stock_movement
        call_count = 0

        def fail_on_second_movement(*args, **kwargs):
            nonlocal call_count
            call_count += 1

            if call_count == 2:
                raise ValidationError("Simulated stock movement failure.")

            return original_call(*args, **kwargs)

        with patch(
            "inventory.sales_service.record_stock_movement",
            side_effect=fail_on_second_movement,
        ):
            with self.assertRaises(ValidationError):
                create_sale(
                    items=[
                        {"product_id": self.product1.pk, "quantity": 2},
                        {"product_id": self.product2.pk, "quantity": 3},
                    ]
                )

        self.product1.refresh_from_db()
        self.product2.refresh_from_db()

        self.assertEqual(self.product1.quantity, 20)
        self.assertEqual(self.product2.quantity, 15)

        self.assertEqual(Sale.objects.count(), 0)
        self.assertEqual(SaleItem.objects.count(), 0)
        self.assertEqual(StockMovement.objects.count(), 0)
