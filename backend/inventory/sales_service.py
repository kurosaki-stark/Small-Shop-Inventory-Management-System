from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Sale, SaleItem, Product, Customer, StockMovement
from .services import record_stock_movement


@transaction.atomic
def create_sale(*, items, customer_id=None):
    if not isinstance(items, (list, tuple)) or not items:
        raise ValidationError("Items must be a non-empty list or tuple.")

    # Validate cart entries and reject duplicate products.
    quantities = {}

    for item in items:
        if not isinstance(item, dict):
            raise ValidationError("Each cart item must be a dictionary.")
        product_id = item.get("product_id")
        quantity = item.get("quantity")

        if not isinstance(product_id, int) or isinstance(product_id, bool):
            raise ValidationError("Invalid product ID.")

        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValidationError("Quantity must be a positive integer.")

        if product_id in quantities:
            raise ValidationError("Duplicate products are not allowed in a sale.")

        quantities[product_id] = quantity

    # Validate customer.
    if customer_id is not None:
        if not Customer.objects.filter(pk=customer_id).exists():
            raise ValidationError("Customer does not exist.")

    # Lock products in consistent order.
    product_ids = sorted(quantities.keys())

    products = {
        product.pk: product
        for product in Product.objects.select_for_update()
        .filter(pk__in=product_ids)
        .order_by("pk")
    }

    if len(products) != len(product_ids):
        raise ValidationError("One or more products do not exist.")

    # Check stock before creating the sale.
    for product_id, quantity in quantities.items():
        product = products[product_id]

        if product.quantity < quantity:
            raise ValidationError(
                f"Insufficient stock for {product.name}. "
                f"Available: {product.quantity}"
            )

    sale = Sale.objects.create(customer_id=customer_id)

    total_amount = Decimal("0.00")

    for product_id in product_ids:
        product = products[product_id]
        quantity = quantities[product_id]
        unit_price = product.selling_price

        sale_item = SaleItem.objects.create(
            sale=sale,
            product=product,
            quantity=quantity,
            unit_price=unit_price,
        )

        total_amount += sale_item.subtotal

        record_stock_movement(
            product_id=product_id,
            movement_type=StockMovement.MovementType.STOCK_OUT,
            quantity=quantity,
            note=f"Sale #{sale.pk}",
            sale_id=sale.pk,
        )

    sale.total_amount = total_amount
    sale.save(update_fields=["total_amount"])

    return sale


@transaction.atomic
def cancel_sale(*, sale_id):
    sale = Sale.objects.select_for_update().get(pk=sale_id)

    if sale.status == Sale.Status.CANCELLED:
        raise ValidationError("This sale has already been cancelled.")

    sale_items = list(
        sale.items.all().order_by("product_id")
    )

    if not sale_items:
        raise ValidationError("Cannot cancel a sale without items.")

    for item in sale_items:
        record_stock_movement(
            product_id=item.product_id,
            movement_type=StockMovement.MovementType.STOCK_IN,
            quantity=item.quantity,
            note=f"Cancellation of Sale #{sale.pk}",
            sale_id=sale.pk,
        )

    sale.status = Sale.Status.CANCELLED
    sale.save(update_fields=["status"])

    return sale
