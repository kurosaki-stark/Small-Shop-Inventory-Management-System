
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Product, StockMovement


@transaction.atomic
def record_stock_movement(
    *, product_id, movement_type, quantity, note="", sale_id=None
):
    if quantity <= 0:
        raise ValidationError("Quantity must be greater than zero.")

    if movement_type not in (
        StockMovement.MovementType.STOCK_IN,
        StockMovement.MovementType.STOCK_OUT,
    ):
        raise ValidationError(
            "Only Stock In and Stock Out are supported currently."
        )

    product = Product.objects.select_for_update().get(pk=product_id)

    if movement_type == StockMovement.MovementType.STOCK_IN:
        product.quantity += quantity

    elif movement_type == StockMovement.MovementType.STOCK_OUT:
        if product.quantity < quantity:
            raise ValidationError(
                f"Insufficient stock! Available quantity: {product.quantity}"
            )

        product.quantity -= quantity

    product.save(update_fields=["quantity", "updated_at"])

    movement = StockMovement.objects.create(
        product=product,
        movement_type=movement_type,
        quantity=quantity,
        sale_id=sale_id,
        note=note,
    )

    return movement
