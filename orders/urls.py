
from django.urls import path
from . import views
from . import esewa_views


urlpatterns = [

    # CUSTOMER CHECKOUT
    path(
        'checkout/',
        views.checkout,
        name='checkout'
    ),

    # ORDER SUCCESS
    path(
        'success/<int:order_id>/',
        views.order_success,
        name='order_success'
    ),

    # CUSTOMER ORDERS
    path(
        'my-orders/',
        views.my_orders,
        name='my_orders'
    ),

    path(
        'detail/<int:order_id>/',
        views.order_detail,
        name='order_detail'
    ),

    # ORDER MANAGEMENT
    path(
        'management/',
        views.order_management,
        name='order_management'
    ),

    path(
        'management/detail/<int:order_id>/',
        views.order_management_detail,
        name='order_management_detail'
    ),

    path(
        'management/update-status/<int:order_id>/',
        views.update_order_status,
        name='update_order_status'
    ),

    path(
        'management/update-payment-status/<int:order_id>/',
        views.update_payment_status,
        name='update_payment_status'
    ),

    # ESEWA PAYMENT
    path(
        'esewa/initiate/<int:order_id>/',
        esewa_views.esewa_initiate,
        name='esewa_initiate'
    ),

    path(
        'esewa/success/',
        esewa_views.esewa_success,
        name='esewa_success'
    ),

    path(
        'esewa/failure/',
        esewa_views.esewa_failure,
        name='esewa_failure'
    ),

]
