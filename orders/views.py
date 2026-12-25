
from decimal import Decimal, InvalidOperation

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Q

from .models import Order, OrderItem
from products.models import Product
import re

# =========================================================
# CHECKOUT
# =========================================================

@login_required
def checkout(request):

    cart = request.session.get('cart', {})

    if not cart:
        return redirect('cart')

    cart_items = []
    total = Decimal('0.00')

    # Prepare cart items
    try:
        for product_id, quantity in cart.items():

            quantity = int(quantity)

            if quantity <= 0:
                raise ValueError

            product = get_object_or_404(
                Product,
                id=product_id
            )

            subtotal = product.price * quantity
            total += subtotal

            cart_items.append({
                'product': product,
                'quantity': quantity,
                'subtotal': subtotal,
            })

    except (ValueError, TypeError, InvalidOperation):
        return redirect('cart')

    if request.method == 'POST':

        customer_name = request.POST.get(
            'customer_name', ''
        ).strip()

        phone = request.POST.get(
            'phone', ''
        ).strip()

        address = request.POST.get(
            'address', ''
        ).strip()

        city = request.POST.get(
            'city', ''
        ).strip()

        payment_method = request.POST.get(
            'payment_method', 'COD'
        ).strip()

        # Validate required customer details
        if not all([
            customer_name,
            phone,
            address,
            city
        ]):
            return render(
                request,
                'orders/checkout.html',
                {
                    'cart_items': cart_items,
                    'total': total,
                    'error': 'Please fill in all customer details.',
                }
            )

        # Validate exactly 10 digits
        if not re.fullmatch(r'[0-9]{10}', phone):
            return render(
                request,
                'orders/checkout.html',
                {
                    'cart_items': cart_items,
                    'total': total,
                    'error': 'Please enter a valid phone number containing exactly 10 digits.',
                }
            )

        # Validate payment method
        valid_payment_methods = [
            choice[0]
            for choice in Order.PAYMENT_METHOD_CHOICES
        ]

        if payment_method not in valid_payment_methods:
            return render(
                request,
                'orders/checkout.html',
                {
                    'cart_items': cart_items,
                    'total': total,
                    'error': 'Please select a valid payment method.',
                }
            )

        # Lock products and validate availability
        with transaction.atomic():

            locked_products = {}
            validated_items = []
            current_total = Decimal('0.00')

            for product_id, quantity in cart.items():

                quantity = int(quantity)

                product = get_object_or_404(
                    Product.objects.select_for_update(),
                    id=product_id
                )

                if not product.is_available:
                    return render(
                        request,
                        'orders/checkout.html',
                        {
                            'cart_items': cart_items,
                            'total': total,
                            'error': (
                                f'{product.name} is currently not available.'
                            ),
                        }
                    )

                if quantity > product.stock:
                    return render(
                        request,
                        'orders/checkout.html',
                        {
                            'cart_items': cart_items,
                            'total': total,
                            'error': (
                                f'Not enough stock for {product.name}. '
                                f'Only {product.stock} {product.unit} available.'
                            ),
                        }
                    )

                locked_products[str(product_id)] = product

                subtotal = product.price * quantity
                current_total += subtotal

                validated_items.append({
                    'product': product,
                    'quantity': quantity,
                    'subtotal': subtotal,
                })

            current_total = current_total.quantize(
                Decimal('0.01')
            )

            # Create the order
            order = Order.objects.create(
                user=request.user,
                customer_name=customer_name,
                phone=phone,
                address=address,
                city=city,
                total_amount=current_total,
                payment_method=payment_method,
                payment_status='Pending',
            )

            # Create order items
            for item in validated_items:

                product = item['product']
                quantity = item['quantity']

                OrderItem.objects.create(
                    order=order,
                    product=product,
                    quantity=quantity,
                    price=product.price,
                    subtotal=item['subtotal'],
                )

                # COD: deduct stock immediately.
                # ESEWA: deduct stock only after verified payment.
                if payment_method == 'COD':

                    product.stock -= quantity

                    product.save(
                        update_fields=['stock']
                    )

        # Clear cart after successful order creation
        request.session['cart'] = {}
        request.session.modified = True

        # Redirect according to payment method
        if payment_method == 'ESEWA':
            return redirect(
                'esewa_initiate',
                order_id=order.id
            )

        return redirect(
            'order_success',
            order_id=order.id
        )

    return render(
        request,
        'orders/checkout.html',
        {
            'cart_items': cart_items,
            'total': total,
        }
    )



# =========================================================
# ORDER SUCCESS
# =========================================================

@login_required
def order_success(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(
        request,
        'orders/order_success.html',
        {
            'order': order,
        }
    )


# =========================================================
# CUSTOMER ORDER HISTORY
# =========================================================

@login_required
def my_orders(request):

    orders = Order.objects.filter(
        user=request.user
    ).order_by('-created_at')

    return render(
        request,
        'orders/my_orders.html',
        {
            'orders': orders,
        }
    )


# =========================================================
# CUSTOMER ORDER DETAIL
# =========================================================

@login_required
def order_detail(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user
    )

    return render(
        request,
        'orders/order_detail.html',
        {
            'order': order,
        }
    )


# =========================================================
# CHECK OWNER / STAFF PERMISSION
# =========================================================

def is_order_manager(user):

    if user.is_superuser:
        return True

    profile = getattr(user, 'profile', None)

    return (
        profile is not None
        and profile.role in ['owner', 'staff']
    )


# =========================================================
# ORDER MANAGEMENT
# =========================================================

@login_required
def order_management(request):

    if not is_order_manager(request.user):
        return redirect('home')

    search = request.GET.get(
        'search', ''
    ).strip()

    status_filter = request.GET.get(
        'status', ''
    ).strip()

    orders = Order.objects.all().order_by('-created_at')

    if search:
        orders = orders.filter(
            Q(id__icontains=search)
            | Q(customer_name__icontains=search)
            | Q(phone__icontains=search)
        )

    valid_statuses = [
        choice[0]
        for choice in Order.STATUS_CHOICES
    ]

    if status_filter in valid_statuses:
        orders = orders.filter(
            status=status_filter
        )

    total_orders = orders.count()

    pending_orders = orders.filter(
        status='Pending'
    ).count()

    processing_orders = orders.filter(
        status='Processing'
    ).count()

    delivered_orders = orders.filter(
        status='Delivered'
    ).count()

    cancelled_orders = orders.filter(
        status='Cancelled'
    ).count()

    paginator = Paginator(orders, 10)

    orders_page = paginator.get_page(
        request.GET.get('page')
    )

    return render(
        request,
        'orders/order_management.html',
        {
            'orders': orders_page,
            'orders_page': orders_page,
            'status_choices': Order.STATUS_CHOICES,
            'search': search,
            'status_filter': status_filter,
            'total_orders': total_orders,
            'pending_orders': pending_orders,
            'processing_orders': processing_orders,
            'delivered_orders': delivered_orders,
            'cancelled_orders': cancelled_orders,
        }
    )


# =========================================================
# UPDATE ORDER STATUS
# =========================================================

@login_required
def update_order_status(request, order_id):

    if not is_order_manager(request.user):
        return redirect('home')

    if request.method == 'POST':

        order = get_object_or_404(
            Order,
            id=order_id
        )

        new_status = request.POST.get(
            'status', ''
        )

        valid_statuses = [
            choice[0]
            for choice in Order.STATUS_CHOICES
        ]

        if new_status in valid_statuses:
            order.status = new_status

            order.save(
                update_fields=['status']
            )

    return redirect('order_management')


# =========================================================
# UPDATE PAYMENT STATUS
# =========================================================

@login_required
def update_payment_status(request, order_id):

    if not is_order_manager(request.user):
        return redirect('home')

    if request.method == 'POST':

        order = get_object_or_404(
            Order,
            id=order_id
        )

        new_payment_status = request.POST.get(
            'payment_status', ''
        )

        # Manual updates are restricted to COD orders
        if order.payment_method == 'COD':

            if new_payment_status in ['Pending', 'Paid']:

                order.payment_status = new_payment_status

                order.save(
                    update_fields=['payment_status']
                )

    return redirect('order_management')


# =========================================================
# OWNER / STAFF ORDER DETAIL
# =========================================================

@login_required
def order_management_detail(request, order_id):

    if not is_order_manager(request.user):
        return redirect('home')

    order = get_object_or_404(
        Order,
        id=order_id
    )

    return render(
        request,
        'orders/order_management_detail.html',
        {
            'order': order,
            'status_choices': Order.STATUS_CHOICES,
        }
    )
