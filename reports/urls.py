
from django.urls import path
from . import views

urlpatterns = [
    path('', views.reports_dashboard, name='reports_dashboard'),
    path('sales/', views.sales_report, name='sales_report'),
    path('orders/', views.order_report, name='order_report'),
    path('inventory/', views.inventory_report, name='inventory_report'),
    path('purchases/', views.purchase_report, name='purchase_report'),
    path('expenses/', views.expense_report, name='expense_report'),
    path('customers/', views.customer_report, name='customer_report'),
    path('customers/export/', views.export_customer_report, name='export_customer_report'),
    path('sales/export/',views.export_sales_report,name='export_sales_report'),
    path('orders/export/', views.export_order_report, name='export_order_report'),
    path('inventory/export/',views.export_inventory_report,name='export_inventory_report'),    
    path('purchases/export/',views.export_purchase_report,name='export_purchase_report'),
    path('expenses/export/',views.export_expense_report,name='export_expense_report'),



]

