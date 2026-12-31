from django.urls import path
from . import views


urlpatterns = [

    path(
        '',
        views.product_list,
        name='products'
    ),

    path(
        'inventory/',
        views.inventory,
        name='inventory'
    ),

    path(
        'inventory/update/<int:pk>/',
        views.update_stock,
        name='update_stock'
    ),

    path(
        '<int:pk>/',
        views.product_detail,
        name='product_detail'
    ),

    path('offers/', views.offers, name='offers'),

    path(
    'promotions/',
    views.promotion_list,
    name='promotion_list'
),

path(
    'promotions/create/',
    views.create_promotion,
    name='create_promotion'
),

path(
    'promotions/<int:pk>/edit/',
    views.edit_promotion,
    name='edit_promotion'
),

path(
    'promotions/<int:pk>/toggle/',
    views.toggle_promotion,
    name='toggle_promotion'
),
]