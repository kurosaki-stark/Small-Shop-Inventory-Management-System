
from rest_framework import serializers

from .models import (
    Category,
    Supplier,
    Product,
    Customer,
    Sale,
    SaleItem,
    StockMovement,
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = "__all__"


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = "__all__"


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = "__all__"
        read_only_fields = (
            "id",
            "quantity",
            "created_at",
            "updated_at",
        )


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = "__all__"


class SaleItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source="product.name",
        read_only=True,
    )
    subtotal = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )

    class Meta:
        model = SaleItem
        fields = (
            "id",
            "product",
            "product_name",
            "quantity",
            "unit_price",
            "subtotal",
        )


class SaleSerializer(serializers.ModelSerializer):
    items = SaleItemSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(
        source="customer.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Sale
        fields = (
            "id",
            "customer",
            "customer_name",
            "items",
            "total_amount",
            "status",
            "created_at",
        )
        read_only_fields = fields


class SaleItemCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)
    quantity = serializers.IntegerField(min_value=1)


class SaleCreateSerializer(serializers.Serializer):
    customer_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )
    items = SaleItemCreateSerializer(many=True, allow_empty=False)


class StockMovementSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(
        source="product.name",
        read_only=True,
    )

    class Meta:
        model = StockMovement
        fields = "__all__"
        read_only_fields = (
            "id",
            "product",
            "product_name",
            "movement_type",
            "quantity",
            "sale",
            "note",
            "created_at",
        )


class StockMovementCreateSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1)

    movement_type = serializers.ChoiceField(
        choices=(
            StockMovement.MovementType.STOCK_IN,
            StockMovement.MovementType.STOCK_OUT,
        )
    )

    quantity = serializers.IntegerField(min_value=1)
    note = serializers.CharField(required=False, allow_blank=True)
