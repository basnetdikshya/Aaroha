
from django.urls import path
from . import views

urlpatterns = [
    # Supplier Payment Management
    path(
        '',
        views.payment_list,
        name='payment_list'
    ),

    path(
        'add/',
        views.payment_create,
        name='payment_create'
    ),

    path(
        '<int:payment_id>/edit/',
        views.payment_edit,
        name='payment_edit'
    ),

    # Supplier Outstanding Balance
    path(
        'outstanding/',
        views.outstanding_balance_list,
        name='outstanding_balance_list'
    ),
]
