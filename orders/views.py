
from decimal import Decimal, InvalidOperation

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.core.paginator import Paginator
from django.db.models import Q
from django.utils import timezone
from .models import Order, OrderItem, Coupon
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

    total = total.quantize(Decimal('0.01'))

    context = {
        'cart_items': cart_items,
        'total': total,
        'subtotal': total,
        'discount': Decimal('0.00'),
        'final_total': total,
        'coupon_code': '',
        'coupon_applied': False,
        'customer_name': '',
        'phone': '',
        'address': '',
        'city': '',
        'payment_method': 'COD',
    }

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

        coupon_code = request.POST.get(
            'coupon_code', ''
        ).strip().upper()

        action = request.POST.get(
            'action', 'place_order'
        )

        # Preserve entered information
        context.update({
            'customer_name': customer_name,
            'phone': phone,
            'address': address,
            'city': city,
            'payment_method': payment_method,
            'coupon_code': coupon_code,
        })

        # -----------------------------------------
        # APPLY COUPON ONLY
        # This does NOT create an order.
        # -----------------------------------------

        if action == 'apply_coupon':

            if not coupon_code:
                context['error'] = (
                    'Please enter a coupon code.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            selected_coupon = Coupon.objects.filter(
                code__iexact=coupon_code
            ).first()

            if selected_coupon is None:
                context['error'] = (
                    'This coupon code does not exist.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            today = timezone.localdate()

            if not selected_coupon.is_active:
                context['error'] = (
                    'This coupon is currently inactive.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            if not (
                selected_coupon.start_date
                <= today
                <= selected_coupon.end_date
            ):
                context['error'] = (
                    'This coupon has expired or is not '
                    'available yet.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            if (
                selected_coupon.usage_limit is not None
                and selected_coupon.usage_count
                >= selected_coupon.usage_limit
            ):
                context['error'] = (
                    'This coupon has reached its usage limit.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            if total < selected_coupon.minimum_order_amount:
                context['error'] = (
                    'Your order does not meet the minimum '
                    f'purchase amount of Rs. '
                    f'{selected_coupon.minimum_order_amount}.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            # Calculate discount
            discount_amount = (
                total
                * selected_coupon.discount_percentage
                / Decimal('100')
            ).quantize(Decimal('0.01'))

            discount_amount = min(
                discount_amount,
                total
            )

            final_total = (
                total - discount_amount
            ).quantize(Decimal('0.01'))

            context.update({
                'subtotal': total,
                'discount': discount_amount,
                'final_total': final_total,
                'coupon_applied': True,
                'success': (
                    f'Coupon {selected_coupon.code} applied '
                    'successfully!'
                ),
            })

            # Important: return without creating an order
            return render(
                request,
                'orders/checkout.html',
                context
            )

        # -----------------------------------------
        # PLACE ORDER
        # -----------------------------------------

        if action == 'place_order':

            # Validate required customer details
            if not all([
                customer_name,
                phone,
                address,
                city
            ]):
                context['error'] = (
                    'Please fill in all customer details.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            # Validate exactly 10 phone digits
            if not re.fullmatch(r'[0-9]{10}', phone):
                context['error'] = (
                    'Please enter a valid phone number '
                    'containing exactly 10 digits.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            # Validate payment method
            valid_payment_methods = [
                choice[0]
                for choice in Order.PAYMENT_METHOD_CHOICES
            ]

            if payment_method not in valid_payment_methods:
                context['error'] = (
                    'Please select a valid payment method.'
                )

                return render(
                    request,
                    'orders/checkout.html',
                    context
                )

            # Lock products and coupon during order creation
            with transaction.atomic():

                validated_items = []
                current_total = Decimal('0.00')

                for product_id, quantity in cart.items():

                    quantity = int(quantity)

                    product = get_object_or_404(
                        Product.objects.select_for_update(),
                        id=product_id
                    )

                    if not product.is_available:
                        context['error'] = (
                            f'{product.name} is currently '
                            'not available.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    if quantity > product.stock:
                        context['error'] = (
                            f'Not enough stock for {product.name}. '
                            f'Only {product.stock} '
                            f'{product.unit} available.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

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

                selected_coupon = None
                discount_amount = Decimal('0.00')

                # Validate coupon again before creating order
                if coupon_code:

                    selected_coupon = (
                        Coupon.objects.select_for_update()
                        .filter(code__iexact=coupon_code)
                        .first()
                    )

                    if selected_coupon is None:
                        context['error'] = (
                            'This coupon code does not exist.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    today = timezone.localdate()

                    if not selected_coupon.is_active:
                        context['error'] = (
                            'This coupon is currently inactive.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    if not (
                        selected_coupon.start_date
                        <= today
                        <= selected_coupon.end_date
                    ):
                        context['error'] = (
                            'This coupon has expired or is '
                            'not available yet.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    if (
                        selected_coupon.usage_limit is not None
                        and selected_coupon.usage_count
                        >= selected_coupon.usage_limit
                    ):
                        context['error'] = (
                            'This coupon has reached its usage limit.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    if (
                        current_total
                        < selected_coupon.minimum_order_amount
                    ):
                        context['error'] = (
                            'Your order does not meet the minimum '
                            f'purchase amount of Rs. '
                            f'{selected_coupon.minimum_order_amount}.'
                        )

                        return render(
                            request,
                            'orders/checkout.html',
                            context
                        )

                    discount_amount = (
                        current_total
                        * selected_coupon.discount_percentage
                        / Decimal('100')
                    ).quantize(Decimal('0.01'))

                    discount_amount = min(
                        discount_amount,
                        current_total
                    )

                # Calculate final payable amount
                final_total = (
                    current_total - discount_amount
                ).quantize(Decimal('0.01'))

                # Create order
                order = Order.objects.create(
                    user=request.user,
                    customer_name=customer_name,
                    phone=phone,
                    address=address,
                    city=city,
                    subtotal_amount=current_total,
                    coupon=selected_coupon,
                    discount_amount=discount_amount,
                    total_amount=final_total,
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
                    # eSewa: deduct stock after verified payment.
                    if payment_method == 'COD':

                        product.stock -= quantity

                        product.save(
                            update_fields=['stock']
                        )

                # Count coupon usage when order is created
                if selected_coupon:

                    selected_coupon.usage_count += 1

                    selected_coupon.save(
                        update_fields=['usage_count']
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
        context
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
