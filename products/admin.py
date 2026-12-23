
from django.contrib import admin
from .models import Category, Product, StockMovement


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'description',
    )


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):

    list_display = (
        'name',
        'category',
        'price',
        'discount_percentage',
        'discounted_price',
        'stock',
        'is_available',
        'created_at',
    )

    list_filter = (
        'category',
        'is_available',
        'discount_percentage',
    )

    search_fields = (
        'name',
        'description',
    )

    list_editable = (
        'discount_percentage',
    )


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):

    list_display = (
        "product",
        "movement_type",
        "quantity_change",
        "stock_before",
        "stock_after",
        "created_at",
    )

    list_filter = (
        "movement_type",
        "created_at",
    )

    search_fields = (
        "product__name",
        "note",
    )

    readonly_fields = (
        "product",
        "movement_type",
        "quantity_change",
        "stock_before",
        "stock_after",
        "note",
        "created_at",
    )
