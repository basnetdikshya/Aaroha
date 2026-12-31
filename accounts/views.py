
from datetime import datetime

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

from .models import UserProfile
from products.models import Product
from orders.models import Order
from suppliers.models import Supplier
from payments.models import Payment
from purchases.models import Purchase
from django.contrib import messages
from django.db import transaction
from products.models import Product, StockMovement
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
import re
# =========================================================
# ROLE REDIRECTION
# =========================================================

def redirect_user_by_role(role):
    role_urls = {
        'owner': 'owner_dashboard',
        'staff': 'staff_dashboard',
        'customer': 'customer_dashboard',
        'supplier': 'supplier_dashboard',
        'rider': 'rider_dashboard',
    }

    url_name = role_urls.get(role)
    return redirect(url_name) if url_name else redirect('login')


# =========================================================
# LOGIN
# =========================================================

def login_view(request):
    if request.method != 'POST':
        return render(request, 'accounts/login.html')

    username = request.POST.get('username', '').strip()
    password = request.POST.get('password', '')

    if not username or not password:
        return render(request, 'accounts/login.html', {
            'error': 'Please enter both username and password.',
            'username': username,
        })

    # Alphabet-only username validation
    if not re.fullmatch(r'[A-Za-z]+', username):
        return render(request, 'accounts/login.html', {
            'error': 'Username must contain English letters only.',
            'username': username,
        })

    user = authenticate(
        request,
        username=username,
        password=password,
    )

    if user is None:
        return render(request, 'accounts/login.html', {
            'error': 'Invalid username or password.',
            'username': username,
        })

    if not user.is_active:
        return render(request, 'accounts/login.html', {
            'error': 'Your account is inactive. Please contact the administrator.',
            'username': username,
        })

    login(request, user)

    if user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=user)
    except UserProfile.DoesNotExist:
        logout(request)
        return render(request, 'accounts/login.html', {
            'error': 'No role has been assigned to this user.',
            'username': username,
        })

    if profile.role not in {
        'owner', 'staff', 'customer', 'supplier', 'rider'
    }:
        logout(request)
        return render(request, 'accounts/login.html', {
            'error': 'Invalid user role.',
            'username': username,
        })

    return redirect_user_by_role(profile.role)


# =========================================================
# LOGOUT
# =========================================================

def logout_view(request):
    logout(request)
    return redirect('home')


# =========================================================
# OWNER DASHBOARD
# =========================================================



@login_required
def owner_dashboard(request):
    # Check owner permission
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role != 'owner':
            return redirect_user_by_role(profile.role)

    today = timezone.localdate()

    # Common rule: paid orders, excluding cancelled orders
    paid_orders = Order.objects.filter(
        payment_status='Paid'
    ).exclude(
        status='Cancelled'
    )

    # Total products
    total_products = Product.objects.count()

    # Low-stock products
    low_stock_products = Product.objects.filter(
        stock__lte=5,
        is_available=True,
    ).order_by('stock')[:5]

    # Total customers
    total_customers = UserProfile.objects.filter(
        role='customer'
    ).count()

    # Total orders
    total_orders = Order.objects.count()

    # Recent orders
    recent_orders = Order.objects.select_related(
        'user'
    ).order_by('-created_at')[:5]

    # Total revenue
    total_revenue = (
        paid_orders.aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    # Today's sales
    today_sales = (
        paid_orders.filter(
            created_at__date=today
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    # This month's sales
    monthly_sales = (
        paid_orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    # Last six months' sales
    sales_chart = []

    for offset in reversed(range(6)):
        month_index = today.year * 12 + today.month - 1 - offset
        year = month_index // 12
        month = month_index % 12 + 1

        revenue = (
            paid_orders.filter(
                created_at__year=year,
                created_at__month=month
            ).aggregate(
                total=Sum('total_amount')
            )['total'] or 0
        )

        sales_chart.append({
            'label': datetime(year, month, 1).strftime('%b %Y'),
            'total': revenue,
        })

    # Calculate chart bar widths
    max_revenue = max(
        (item['total'] for item in sales_chart),
        default=0
    )

    for item in sales_chart:
        item['width'] = (
            float(item['total']) / float(max_revenue) * 100
            if max_revenue else 0
        )

    # ----------------------------------
    # SUPPLIER PAYMENT MANAGEMENT
    # ----------------------------------

    all_payments = Payment.objects.all()

    # Total number of payment records
    total_payments = all_payments.count()

    # Completed payments
    completed_payments = all_payments.filter(
        status='Completed'
    )

    completed_payment_count = completed_payments.count()

    completed_payment_amount = (
        completed_payments.aggregate(
            total=Sum('amount')
        )['total'] or 0
    )

    # Pending payments
    pending_payments = all_payments.filter(
        status='Pending'
    )

    pending_payment_count = pending_payments.count()

    pending_payment_amount = (
        pending_payments.aggregate(
            total=Sum('amount')
        )['total'] or 0
    )

    # Failed payments
    failed_payments = all_payments.filter(
        status='Failed'
    )

    failed_payment_count = failed_payments.count()

    failed_payment_amount = (
        failed_payments.aggregate(
            total=Sum('amount')
        )['total'] or 0
    )

    # Total recorded supplier payment amount
    total_supplier_payment_amount = (
        all_payments.aggregate(
            total=Sum('amount')
        )['total'] or 0
    )

    # Recent supplier payments
    recent_payments = all_payments.select_related(
        'supplier',
        'purchase'
    ).order_by('-payment_date', '-id')[:5]


    # ----------------------------------
    # SUPPLIER OUTSTANDING BALANCE
    # ----------------------------------

    # Total value of received purchases
    total_received_purchase_amount = (
        Purchase.objects.filter(
            status='Received'
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    # Completed payments against received purchases
    total_paid_for_received_purchases = (
        Payment.objects.filter(
            status='Completed',
            purchase__status='Received'
        ).aggregate(
            total=Sum('amount')
        )['total'] or 0
    )

    # Remaining supplier balance
    total_outstanding_balance = (
        total_received_purchase_amount -
        total_paid_for_received_purchases
    )

    # Prevent negative outstanding balance
    total_outstanding_balance = max(
        total_outstanding_balance, 0
    )


    context = {
        # Existing dashboard data
        'total_products': total_products,
        'total_orders': total_orders,
        'total_customers': total_customers,
        'total_revenue': total_revenue,
        'today_sales': today_sales,
        'monthly_sales': monthly_sales,
        'sales_chart': sales_chart,
        'recent_orders': recent_orders,
        'low_stock_products': low_stock_products,

        # New supplier payment data
        'total_payments': total_payments,
        'completed_payment_count': completed_payment_count,
        'completed_payment_amount': completed_payment_amount,
        'pending_payment_count': pending_payment_count,
        'pending_payment_amount': pending_payment_amount,
        'failed_payment_count': failed_payment_count,
        'failed_payment_amount': failed_payment_amount,
        'total_supplier_payment_amount': total_supplier_payment_amount,
        'recent_payments': recent_payments,
                # Supplier outstanding balance
        'total_received_purchase_amount': total_received_purchase_amount,
        'total_paid_for_received_purchases': total_paid_for_received_purchases,
        'total_outstanding_balance': total_outstanding_balance,
    }

    return render(request, 'dashboard/owner.html', context)


# =========================================================
# STAFF DASHBOARD
# =========================================================

@login_required
def staff_dashboard(request):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'staff':
        return redirect_user_by_role(profile.role)

    return render(request, 'dashboard/staff.html')


# =========================================================
# CUSTOMER DASHBOARD - MISSING FUNCTION ADDED
# =========================================================


@login_required
def customer_dashboard(request):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'customer':
        return redirect_user_by_role(profile.role)

    # Fetch orders belonging only to the logged-in customer.
    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    context = {
        'orders': orders,
        'total_orders': orders.count(),
        'pending_orders': orders.filter(status='Pending').count(),
        'delivered_orders': orders.filter(status='Delivered').count(),
    }

    return render(request, 'dashboard/customer.html', context)



@login_required
def customer_order_detail(request, order_id):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'customer':
        return redirect_user_by_role(profile.role)

    # Customers can access only their own orders.
    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(
        request,
        'dashboard/customer_order_detail.html',
        {'order': order}
    )




@login_required
def customer_cancel_order(request, order_id):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'customer':
        return redirect_user_by_role(profile.role)

    if request.method != 'POST':
        return redirect(
            'customer_order_detail',
            order_id=order_id
        )

    with transaction.atomic():

        # Lock the order to prevent duplicate cancellation.
        order = get_object_or_404(
            Order.objects.select_for_update(),
            id=order_id,
            user=request.user
        )

        # Customers can cancel only Pending or Confirmed orders.
        if order.status in ['Pending', 'Confirmed']:

            # Restore stock for every product in the order.
            for item in order.items.all():

                product = Product.objects.select_for_update().get(
                    pk=item.product_id
                )

                stock_before = product.stock
                stock_after = stock_before + item.quantity

                product.stock = stock_after

                product.save(
                    update_fields=['stock', 'updated_at']
                )

                # Record the stock restoration.
                StockMovement.objects.create(
                    product=product,
                    movement_type='return',
                    quantity_change=item.quantity,
                    stock_before=stock_before,
                    stock_after=stock_after,
                    note=f'Restock from cancelled Order #{order.id}'
                )

            # Update order status after stock restoration.
            order.status = 'Cancelled'

            order.save(
                update_fields=['status', 'updated_at']
            )

            messages.success(
                request,
                f'Order #{order.id} has been cancelled successfully. '
                'Product stock has been restored.'
            )

        else:
            messages.error(
                request,
                'This order can no longer be cancelled.'
            )

    return redirect(
        'customer_order_detail',
        order_id=order.id
    )




# =========================================================
# SUPPLIER DASHBOARD
# =========================================================


@login_required
def supplier_dashboard(request):

    # Superuser should use the Owner Dashboard
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    # Verify the logged-in user's role
    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'supplier':
        return redirect_user_by_role(profile.role)

    from django.db.models import Sum
    from decimal import Decimal
    from suppliers.models import Supplier

    # Get only the supplier linked to the logged-in account
    supplier = Supplier.objects.filter(
        user=request.user
    ).first()

    # Default values when no supplier profile is linked
    purchases = []
    payments = []

    total_received_purchase_amount = Decimal('0.00')
    total_completed_payment_amount = Decimal('0.00')
    total_outstanding_balance = Decimal('0.00')

    received_purchase_count = 0
    total_payment_count = 0

    if supplier:

        # Supplier's purchase history
        purchases = supplier.purchases.prefetch_related(
            'items__product'
        ).order_by('-purchase_date')

        # Supplier's payment history
        payments = supplier.payments.select_related(
            'purchase'
        ).order_by('-payment_date')

        # Count received purchases
        received_purchases = supplier.purchases.filter(
            status='Received'
        )

        received_purchase_count = received_purchases.count()

        # Total value of received purchases
        total_received_purchase_amount = (
            received_purchases.aggregate(
                total=Sum('total_amount')
            )['total'] or Decimal('0.00')
        )

        # Only completed payments against received purchases
        completed_payments = supplier.payments.filter(
            status='Completed',
            purchase__status='Received'
        )

        total_completed_payment_amount = (
            completed_payments.aggregate(
                total=Sum('amount')
            )['total'] or Decimal('0.00')
        )

        # Calculate remaining outstanding balance
        total_outstanding_balance = max(
            total_received_purchase_amount -
            total_completed_payment_amount,
            Decimal('0.00')
        )

        total_payment_count = payments.count()

    context = {
        'supplier': supplier,
        'purchases': purchases,
        'payments': payments,

        'total_received_purchase_amount': total_received_purchase_amount,
        'total_completed_payment_amount': total_completed_payment_amount,
        'total_outstanding_balance': total_outstanding_balance,

        'received_purchase_count': received_purchase_count,
        'total_payment_count': total_payment_count,
    }

    return render(
        request,
        'dashboard/supplier.html',
        context
    )


# =========================================================
# RIDER DASHBOARD
# =========================================================

@login_required
def rider_dashboard(request):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'rider':
        return redirect_user_by_role(profile.role)

    assigned_orders = Order.objects.filter(
        rider=request.user
    ).order_by('-created_at')

    context = {
        'assigned_orders': assigned_orders,
        'total_orders': assigned_orders.count(),
        'pending_orders': assigned_orders.filter(
            status='Pending'
        ).count(),
        'processing_orders': assigned_orders.filter(
            status='Processing'
        ).count(),
        'delivered_orders': assigned_orders.filter(
            status='Delivered'
        ).count(),
        'recent_orders': assigned_orders[:5],
    }

    return render(request, 'dashboard/rider.html', context)


# =========================================================
# OWNER / STAFF ORDER MANAGEMENT
# =========================================================

@login_required
def manage_orders(request):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    orders = Order.objects.all().order_by('-created_at')

    return render(request, 'accounts/manage_orders.html', {
        'orders': orders,
    })



@login_required
def manage_order_detail(request, order_id):
    # Only Owner and Staff can manage orders.
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    order = get_object_or_404(Order, id=order_id)

    # Get all active delivery riders.
    riders = User.objects.filter(
        profile__role='rider',
        is_active=True,
    ).order_by('first_name', 'last_name', 'username')

    if request.method == 'POST':

        # ---------------------------------
        # UPDATE ORDER STATUS
        # ---------------------------------
        if 'status' in request.POST:
            new_status = request.POST.get('status')

            allowed_transitions = {
                'Pending': ['Confirmed', 'Cancelled'],
                'Confirmed': ['Processing', 'Cancelled'],
                'Processing': ['Shipped', 'Cancelled'],
                'Shipped': ['Delivered'],
                'Delivered': [],
                'Cancelled': [],
            }

            if new_status in allowed_transitions.get(order.status, []):

                # A rider must be assigned before shipping.
                if new_status == 'Shipped' and not order.rider:
                    return redirect(
                        'manage_order_detail',
                        order_id=order.id
                    )

                order.status = new_status
                order.save(update_fields=['status', 'updated_at'])

        # ---------------------------------
        # ASSIGN OR CHANGE RIDER
        # ---------------------------------
        elif 'rider' in request.POST:

            # Do not change rider on completed or cancelled orders.
            if order.status not in ['Delivered', 'Cancelled']:

                rider_id = request.POST.get('rider')

                if rider_id:
                    try:
                        rider = User.objects.get(
                            id=rider_id,
                            profile__role='rider',
                            is_active=True,
                        )
                        order.rider = rider
                        order.save(update_fields=['rider', 'updated_at'])

                    except User.DoesNotExist:
                        pass

                else:
                    order.rider = None
                    order.save(update_fields=['rider', 'updated_at'])

        return redirect(
            'manage_order_detail',
            order_id=order.id
        )

    return render(request, 'accounts/manage_order_detail.html', {
        'order': order,
        'riders': riders,
    })

# =========================================================
# SALES MANAGEMENT
# =========================================================

@login_required
def sales_management(request):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    orders = Order.objects.all().order_by('-created_at')

    total_sales = (
        Order.objects.exclude(
            status='Cancelled'
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    today = timezone.localdate()

    today_sales = (
        Order.objects.filter(
            created_at__date=today
        ).exclude(
            status='Cancelled'
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    month_start = datetime(today.year, today.month, 1)

    month_sales = (
        Order.objects.filter(
            created_at__gte=month_start
        ).exclude(
            status='Cancelled'
        ).aggregate(
            total=Sum('total_amount')
        )['total'] or 0
    )

    context = {
        'orders': orders,
        'total_sales': total_sales,
        'today_sales': today_sales,
        'month_sales': month_sales,
        'total_orders': Order.objects.count(),
    }

    return render(request, 'accounts/sales_management.html', context)


@login_required
def sales_detail(request, order_id):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    order = get_object_or_404(Order, id=order_id)

    return render(request, 'accounts/sales_detail.html', {
        'order': order,
    })


# =========================================================
# CUSTOMER MANAGEMENT
# =========================================================

@login_required
def customer_management(request):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    customers = User.objects.filter(
        profile__role='customer'
    ).order_by('-date_joined')

    search_query = request.GET.get('search', '').strip()

    if search_query:
        customers = customers.filter(
            Q(username__icontains=search_query)
            | Q(first_name__icontains=search_query)
            | Q(last_name__icontains=search_query)
            | Q(email__icontains=search_query)
        )

    status_filter = request.GET.get('status', '').strip()

    if status_filter == 'active':
        customers = customers.filter(is_active=True)
    elif status_filter == 'inactive':
        customers = customers.filter(is_active=False)

    context = {
        'customers': customers,
        'search_query': search_query,
        'status_filter': status_filter,
    }

    return render(request, 'accounts/customer_management.html', context)


@login_required
def toggle_customer_status(request, customer_id):
    if request.method != 'POST':
        return redirect('customer_management')

    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    customer = get_object_or_404(
        User,
        id=customer_id,
        profile__role='customer',
    )

    customer.is_active = not customer.is_active
    customer.save(update_fields=['is_active'])

    return redirect('customer_management')


@login_required
def customer_detail(request, user_id):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    customer = get_object_or_404(
        User,
        id=user_id,
        profile__role='customer',
    )

    orders = Order.objects.filter(
        user=customer
    ).order_by('-created_at')

    context = {
        'customer': customer,
        'orders': orders,
        'total_orders': orders.count(),
        'delivered_orders': orders.filter(status='Delivered').count(),
        'pending_orders': orders.filter(status='Pending').count(),
        'total_spent': (
            orders.exclude(
                status='Cancelled'
            ).aggregate(
                total=Sum('total_amount')
            )['total'] or 0
        ),
    }

    return render(request, 'accounts/customer_detail.html', context)


# =========================================================
# RIDER MANAGEMENT
# =========================================================

@login_required
def rider_management(request):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    riders = User.objects.filter(
        profile__role='rider'
    ).order_by('-date_joined')

    return render(request, 'accounts/rider_management.html', {
        'riders': riders,
    })


@login_required
def add_rider(request):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')

        form_context = {
            'username': username,
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
        }

        if not username or not password:
            return render(request, 'accounts/add_rider.html', {
                **form_context,
                'error': 'Username and password are required.',
            })

        if User.objects.filter(username=username).exists():
            return render(request, 'accounts/add_rider.html', {
                **form_context,
                'error': 'Username already exists.',
            })

        rider = User.objects.create_user(
            username=username,
            password=password,
            first_name=first_name,
            last_name=last_name,
            email=email,
            is_active=True,
        )

        UserProfile.objects.create(user=rider, role='rider')

        return redirect('rider_management')

    return render(request, 'accounts/add_rider.html')


@login_required
def toggle_rider_status(request, rider_id):
    if request.method != 'POST':
        return redirect('rider_management')

    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    rider = get_object_or_404(
        User,
        id=rider_id,
        profile__role='rider',
    )

    rider.is_active = not rider.is_active
    rider.save(update_fields=['is_active'])

    return redirect('rider_management')


@login_required
def edit_rider(request, rider_id):
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect_user_by_role(profile.role)

    rider = get_object_or_404(
        User,
        id=rider_id,
        profile__role='rider',
    )

    if request.method == 'POST':
        rider.first_name = request.POST.get('first_name', '').strip()
        rider.last_name = request.POST.get('last_name', '').strip()
        rider.email = request.POST.get('email', '').strip()

        password = request.POST.get('password', '')

        if password:
            rider.set_password(password)

        rider.save()

        return redirect('rider_management')

    return render(request, 'accounts/edit_rider.html', {
        'rider': rider,
    })


# =========================================================
# RIDER ORDER DETAIL
# =========================================================


@login_required
def rider_order_detail(request, order_id):
    # Superusers should use the Owner Dashboard.
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    # Check user role.
    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'rider':
        return redirect_user_by_role(profile.role)

    # Rider can access only their assigned orders.
    order = get_object_or_404(
        Order,
        id=order_id,
        rider=request.user,
    )

    if request.method == 'POST':
        new_status = request.POST.get('status')

        # Rider can only update delivery progress.
        allowed_transitions = {
            'Processing': ['Shipped'],
            'Shipped': ['Delivered'],
            'Delivered': [],
            'Cancelled': [],
        }

        if new_status in allowed_transitions.get(order.status, []):
            order.status = new_status
            order.save(update_fields=['status', 'updated_at'])

        return redirect(
            'rider_order_detail',
            order_id=order.id
        )

    return render(
        request,
        'dashboard/rider_order_detail.html',
        {'order': order}
    )



# =========================================================
# RIDER DELIVERY HISTORY
# =========================================================

@login_required
def rider_delivery_history(request):
    if request.user.is_superuser:
        return redirect('owner_dashboard')

    try:
        profile = UserProfile.objects.get(user=request.user)
    except UserProfile.DoesNotExist:
        logout(request)
        return redirect('login')

    if profile.role != 'rider':
        return redirect_user_by_role(profile.role)

    delivered_orders = Order.objects.filter(
        rider=request.user,
        status='Delivered',
    ).order_by('-updated_at')

    return render(request, 'dashboard/rider_delivery_history.html', {
        'delivered_orders': delivered_orders,
    })



@login_required
def customer_profile(request):

    # Only customers can access this page.
    try:
        profile = request.user.profile
    except UserProfile.DoesNotExist:
        return redirect('login')

    if profile.role != 'customer':
        return redirect_user_by_role(profile.role)

    if request.method == 'POST':

        first_name = request.POST.get(
            'first_name', ''
        ).strip()

        last_name = request.POST.get(
            'last_name', ''
        ).strip()

        email = request.POST.get(
            'email', ''
        ).strip()

        # Check whether another user already uses this email.
        if email and User.objects.filter(
            email__iexact=email
        ).exclude(pk=request.user.pk).exists():

            messages.error(
                request,
                'This email address is already being used.'
            )

        else:

            request.user.first_name = first_name
            request.user.last_name = last_name
            request.user.email = email

            request.user.save()

            messages.success(
                request,
                'Your profile has been updated successfully!'
            )

            return redirect('customer_profile')

    context = {
        'user': request.user,
    }

    return render(
        request,
        'accounts/customer_profile.html',
        context
    )

# =========================================================
# CUSTOMER REGISTRATION
# =========================================================
def register_view(request):

    # Redirect already authenticated users
    if request.user.is_authenticated:
        profile = getattr(request.user, 'profile', None)

        if profile:
            return redirect_user_by_role(profile.role)

        return redirect('home')

    if request.method == 'POST':

        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')
        terms = request.POST.get('terms')

        # Required field validation
        if not all([
            first_name,
            username,
            email,
            password,
            confirm_password
        ]):
            return render(request, 'accounts/register.html', {
                'error': 'Please fill in all required fields.'
            })

        # Alphabet-only username validation
        if not re.fullmatch(r'[A-Za-z]+', username):
            return render(request, 'accounts/register.html', {
                'error': 'Username must contain English letters only.'
            })

        # Email validation
        try:
            validate_email(email)
        except ValidationError:
            return render(request, 'accounts/register.html', {
                'error': 'Please enter a valid email address.'
            })

        # Terms validation
        if not terms:
            return render(request, 'accounts/register.html', {
                'error': 'Please accept the terms and conditions.'
            })

        # Username uniqueness validation
        if User.objects.filter(username__iexact=username).exists():
            return render(request, 'accounts/register.html', {
                'error': 'This username is already taken.'
            })

        # Email uniqueness validation
        if User.objects.filter(email__iexact=email).exists():
            return render(request, 'accounts/register.html', {
                'error': 'This email address is already registered.'
            })

        # Password matching
        if password != confirm_password:
            return render(request, 'accounts/register.html', {
                'error': 'Passwords do not match.'
            })

        # Password strength validation
        try:
            validate_password(password)
        except ValidationError as errors:
            return render(request, 'accounts/register.html', {
                'error': ' '.join(errors.messages)
            })

        # Create customer account and profile together
        with transaction.atomic():

            user = User.objects.create_user(
                username=username,
                first_name=first_name,
                last_name=last_name,
                email=email,
                password=password,
                is_active=True
            )

            UserProfile.objects.create(
                user=user,
                role='customer'
            )

        messages.success(
            request,
            'Your AAROHA account has been created successfully. Please log in.'
        )

        return redirect('login')

    # Display registration page on GET request
    return render(request, 'accounts/register.html')


# =====================================================
# AAROHA CUSTOMER SERVICE INFORMATION PAGES
# =====================================================

def delivery_information(request):
    return render(
        request,
        'customer_service/delivery_information.html'
    )


def privacy_policy(request):
    return render(
        request,
        'customer_service/privacy_policy.html'
    )


def terms_conditions(request):
    return render(
        request,
        'customer_service/terms_conditions.html'
    )