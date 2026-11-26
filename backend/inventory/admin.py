
from django.contrib import admin
from .models import (
    Category,
    Supplier,
    Product,
    Customer,
    Sale,
    SaleItem,
    StockMovement
)
from django.core.exceptions import ValidationError
from .services import record_stock_movement

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'phone', 'email')
    search_fields = ('name', 'phone')


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = (
        'sku', 'name', 'category', 'supplier',
        'selling_price', 'quantity', 'reorder_level'
    )
    search_fields = ('sku', 'name')
    list_filter = ('category', 'supplier')
    list_editable = ('reorder_level',)
    ordering = ('name',)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'phone', 'email')
    search_fields = ('name', 'phone')


@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'customer', 'total_amount', 'status', 'created_at')
    list_filter = ('status', 'created_at')


@admin.register(SaleItem)
class SaleItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'sale', 'product', 'quantity', 'unit_price')



@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        'id', 'product', 'movement_type',
        'quantity', 'created_at'
    )
    list_filter = ('movement_type', 'created_at')
    search_fields = ('product__name', 'product__sku')

    def save_model(self, request, obj, form, change):
        if change:
            raise ValidationError(
                "Stock movements cannot be edited."
            )

        movement = record_stock_movement(
            product_id=obj.product_id,
            movement_type=obj.movement_type,
            quantity=obj.quantity,
            note=obj.note,
        )

        obj.pk = movement.pk

    # def has_change_permission(self, request, obj=None):
    #     return False

    def has_delete_permission(self, request, obj=None):
        return False
