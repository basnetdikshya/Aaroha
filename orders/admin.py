
from django.contrib import admin
from .models import Order, OrderItem, EsewaTransaction


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'customer_name',
        'phone',
        'total_amount',
        'payment_method',
        'payment_status',
        'status',
        'created_at',
    )

    list_filter = (
        'status',
        'payment_method',
        'payment_status',
        'created_at',
    )

    search_fields = (
        'customer_name',
        'phone',
    )

    inlines = [
        OrderItemInline
    ]


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):

    list_display = (
        'order',
        'product',
        'quantity',
        'price',
        'subtotal',
    )


@admin.register(EsewaTransaction)
class EsewaTransactionAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'order',
        'transaction_uuid',
        'amount',
        'status',
        'gateway_status',
        'gateway_reference_id',
        'created_at',
    )

    list_filter = (
        'status',
        'gateway_status',
        'created_at',
    )

    search_fields = (
        'transaction_uuid',
        'gateway_reference_id',
        'order__id',
        'order__customer_name',
    )

    readonly_fields = (
        'transaction_uuid',
        'product_code',
        'amount',
        'response_data',
        'verified_at',
        'created_at',
        'updated_at',
    )
