from django.urls import path
from . import views 
from django.contrib.auth import views as auth_views
from django.urls import reverse_lazy
urlpatterns = [

    # Login
    path(
        'login/',
        views.login_view,
        name='login'
    ),

    # Logout
    path(
        'logout/',
        views.logout_view,
        name='logout'
    ),

    # Owner
    path(
        'owner/',
        views.owner_dashboard,
        name='owner_dashboard'
    ),

    # Staff
    path(
        'staff/',
        views.staff_dashboard,
        name='staff_dashboard'
    ),

    # Customer
    path(
        'customer/',
        views.customer_dashboard,
        name='customer_dashboard'
    ),


    path(
        'customer/profile/',
        views.customer_profile,
        name='customer_profile'
    ),


    path(
    'customer/order/<int:order_id>/',
    views.customer_order_detail,
    name='customer_order_detail'
),

path(
    'customer/order/<int:order_id>/cancel/',
    views.customer_cancel_order,
    name='customer_cancel_order'
),

    # Supplier
    path(
        'supplier/',
        views.supplier_dashboard,
        name='supplier_dashboard'
    ),

    # Delivery Rider
    path(
        'rider/',
        views.rider_dashboard,
        name='rider_dashboard'
    ),

   path('manage-orders/', views.manage_orders, name='manage_orders'),
   path('manage-orders/<int:order_id>/', views.manage_order_detail, name='manage_order_detail'),
   path('sales/', views.sales_management, name='sales_management'),
   path( 'sales/<int:order_id>/',views.sales_detail,name='sales_detail'),
   path('customers/', views.customer_management, name='customer_management'),
   path('customers/<int:user_id>/',views.customer_detail,name='customer_detail'),
   path('customers/<int:customer_id>/toggle-status/',views.toggle_customer_status,name='toggle_customer_status'),
   path('riders/',views.rider_management,name='rider_management'),
   path('riders/add/',views.add_rider,name='add_rider'),
   path('riders/<int:rider_id>/toggle-status/',views.toggle_rider_status,name='toggle_rider_status'),
   path('riders/<int:rider_id>/edit/',views.edit_rider,name='edit_rider'),
   path('rider/order/<int:order_id>/',views.rider_order_detail, name='rider_order_detail'),
   path('rider/history/',views.rider_delivery_history,name='rider_delivery_history'),

   # Customer Registration
path(
    'register/',
    views.register_view,
    name='register'
),

# Forgot Password
path(
    'password-reset/',
    auth_views.PasswordResetView.as_view(
        template_name='accounts/password_reset.html',
        email_template_name='accounts/password_reset_email.html',
        subject_template_name='accounts/password_reset_subject.txt',
        success_url='/accounts/password-reset/done/'
    ),
    name='password_reset'
),

path(
    'password-reset/done/',
    auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html'
    ),
    name='password_reset_done'
),

path(
    'reset/<uidb64>/<token>/',
    auth_views.PasswordResetConfirmView.as_view(
        template_name='accounts/password_reset_confirm.html',
        success_url='/accounts/reset/done/'
    ),
    name='password_reset_confirm'
),

path(
    'reset/done/',
    auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html'
    ),
    name='password_reset_complete'
),

    # CUSTOMER SERVICE PAGES

    path(
        'delivery-information/',
        views.delivery_information,
        name='delivery_information'
    ),

    path(
        'privacy-policy/',
        views.privacy_policy,
        name='privacy_policy'
    ),

    path(
        'terms-conditions/',
        views.terms_conditions,
        name='terms_conditions'
    ),
]