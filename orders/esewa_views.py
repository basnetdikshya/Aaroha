
import base64
import binascii
import json
import uuid

from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.utils import timezone

from .models import Order, EsewaTransaction
from products.models import Product

from .esewa import (
    generate_esewa_signature,
    verify_esewa_signature,
    check_esewa_transaction_status,
)


# =========================================================
# ESEWA PAYMENT INITIATION
# =========================================================

@login_required
def esewa_initiate(request, order_id):

    order = get_object_or_404(
        Order,
        id=order_id,
        user=request.user,
        payment_method='ESEWA',
    )

    if order.payment_status == 'Paid':
        return redirect(
            'order_success',
            order_id=order.id
        )

    if order.status == 'Cancelled':
        messages.error(
            request,
            'This order has been cancelled.'
        )
        return redirect('my_orders')

    # Generate a unique transaction UUID.
    transaction_uuid = str(uuid.uuid4())

    total_amount = Decimal(
        order.total_amount
    ).quantize(Decimal('0.01'))

    amount_string = format(total_amount, '.2f')

    signed_field_names = (
        'total_amount,transaction_uuid,product_code'
    )

    payment_data = {
        'amount': amount_string,
        'tax_amount': '0',
        'total_amount': amount_string,
        'transaction_uuid': transaction_uuid,
        'product_code': settings.ESEWA_PRODUCT_CODE,
        'product_service_charge': '0',
        'product_delivery_charge': '0',

        'success_url': request.build_absolute_uri(
            reverse('esewa_success')
        ),

        'failure_url': request.build_absolute_uri(
            reverse('esewa_failure')
        ),

        'signed_field_names': signed_field_names,
    }

    payment_data['signature'] = generate_esewa_signature(
        payment_data,
        signed_field_names,
    )

    # Save the payment attempt.
    EsewaTransaction.objects.create(
        order=order,
        transaction_uuid=transaction_uuid,
        product_code=settings.ESEWA_PRODUCT_CODE,
        amount=total_amount,
        status='Initiated',
    )

    return render(
        request,
        'orders/esewa_payment.html',
        {
            'payment_url': settings.ESEWA_PAYMENT_URL,
            'payment_data': payment_data,
        }
    )


# =========================================================
# ESEWA SUCCESS RETURN
# =========================================================

def esewa_success(request):

    encoded_data = request.GET.get('data', '')

    if not encoded_data:
        messages.warning(
            request,
            'Payment response was not received. '
            'Please check your order.'
        )
        return redirect('my_orders')

    try:
        # A plus sign in Base64 can arrive as a space
        # after URL query-string decoding.
        encoded_data = encoded_data.replace(' ', '+')

        decoded_data = base64.b64decode(
            encoded_data,
            validate=True,
        ).decode('utf-8')

        response_data = json.loads(decoded_data)

        if not isinstance(response_data, dict):
            raise ValueError('Invalid response.')

    except (
        ValueError,
        UnicodeDecodeError,
        binascii.Error,
        json.JSONDecodeError,
    ):
        messages.error(
            request,
            'Invalid eSewa payment response.'
        )
        return redirect('my_orders')

    # Check required signed fields.
    signed_names = {
        field.strip()
        for field in response_data.get(
            'signed_field_names', ''
        ).split(',')
        if field.strip()
    }

    required_fields = {
        'status',
        'total_amount',
        'transaction_uuid',
        'product_code',
    }

    if not required_fields.issubset(signed_names):
        messages.error(
            request,
            'Payment response is missing required signed fields.'
        )
        return redirect('my_orders')

    # Verify eSewa response signature.
    if not verify_esewa_signature(response_data):
        messages.error(
            request,
            'eSewa payment signature verification failed.'
        )
        return redirect('my_orders')

    if response_data.get('status') != 'COMPLETE':
        messages.warning(
            request,
            'eSewa has not confirmed a completed payment.'
        )
        return redirect('my_orders')

    transaction_uuid = response_data.get(
        'transaction_uuid'
    )

    if not transaction_uuid:
        messages.error(
            request,
            'Transaction reference is missing.'
        )
        return redirect('my_orders')

    # Find our locally created transaction.
    esewa_transaction = get_object_or_404(
        EsewaTransaction,
        transaction_uuid=transaction_uuid,
    )

    # Check product code.
    if (
        response_data.get('product_code')
        != esewa_transaction.product_code
    ):
        messages.error(
            request,
            'Payment product code does not match.'
        )
        return redirect('my_orders')

    # Check amount from the signed response.
    try:
        response_amount = Decimal(
            str(response_data.get('total_amount')).replace(',', '')
        ).quantize(Decimal('0.01'))

    except (InvalidOperation, TypeError, ValueError):
        messages.error(
            request,
            'Invalid payment amount received.'
        )
        return redirect('my_orders')

    if response_amount != esewa_transaction.amount:
        messages.error(
            request,
            'Payment amount does not match your order.'
        )
        return redirect('my_orders')

    # Do not trust the browser response alone.
    # Ask eSewa directly for the transaction status.
    try:
        status_result = check_esewa_transaction_status(
            transaction_uuid,
            esewa_transaction.amount,
        )

    except Exception:
        messages.warning(
            request,
            'Payment verification is temporarily unavailable. '
            'Your payment has not been marked as successful. '
            'Please check your order again later.'
        )
        return redirect('my_orders')

    gateway_status = str(
        status_result.get('status', '')
    ).upper()

    # Verify the server-side status response.
    try:
        status_amount = Decimal(
            str(status_result.get('total_amount')).replace(',', '')
        ).quantize(Decimal('0.01'))

    except (InvalidOperation, TypeError, ValueError):
        status_amount = None

    if (
        status_result.get('transaction_uuid') != transaction_uuid
        or status_result.get('product_code') != esewa_transaction.product_code
        or status_amount != esewa_transaction.amount
    ):
        messages.error(
            request,
            'eSewa transaction details could not be verified.'
        )
        return redirect('my_orders')

    if gateway_status != 'COMPLETE':

        with transaction.atomic():

            locked_transaction = (
                EsewaTransaction.objects.select_for_update().get(
                    id=esewa_transaction.id
                )
            )

            if locked_transaction.status != 'Completed':
                locked_transaction.gateway_status = gateway_status
                locked_transaction.response_data = status_result

                if gateway_status in ['NOT_FOUND', 'CANCELED']:
                    locked_transaction.status = 'Failed'

                locked_transaction.save()

        messages.warning(
            request,
            f'Payment is not complete. '
            f'Current eSewa status: {gateway_status or "Unknown"}.'
        )

        return redirect('my_orders')

    # =====================================================
    # PAYMENT CONFIRMED: UPDATE ORDER AND INVENTORY
    # =====================================================

    stock_issue = False
    duplicate_payment = False

    with transaction.atomic():

        locked_transaction = (
            EsewaTransaction.objects.select_for_update().get(
                id=esewa_transaction.id
            )
        )

        locked_order = Order.objects.select_for_update().get(
            id=locked_transaction.order_id
        )

        # Avoid processing the same transaction twice.
        if locked_transaction.status == 'Completed':
            return redirect(
                'order_success',
                order_id=locked_order.id
            )

        # Another payment attempt may already have paid this order.
        if locked_order.payment_status == 'Paid':

            duplicate_payment = True

            locked_transaction.status = 'Completed'
            locked_transaction.gateway_status = 'COMPLETE'
            locked_transaction.gateway_reference_id = str(
                status_result.get('ref_id') or ''
            )
            locked_transaction.response_data = {
                'gateway_response': status_result,
                'duplicate_payment': True,
                'manual_review_required': True,
            }
            locked_transaction.verified_at = timezone.now()

            locked_transaction.save()

        else:

            # Lock all products in a consistent order.
            order_items = list(
                locked_order.items.all().order_by('product_id')
            )

            product_ids = [
                item.product_id
                for item in order_items
            ]

            locked_products = {
                product.id: product
                for product in Product.objects.select_for_update()
                .filter(id__in=product_ids)
                .order_by('id')
            }

            # Check all stock before deducting anything.
            for item in order_items:

                product = locked_products.get(
                    item.product_id
                )

                if (
                    product is None
                    or product.stock < item.quantity
                    or not product.is_available
                ):
                    stock_issue = True
                    break

            # Payment is confirmed regardless of stock availability.
            locked_order.payment_status = 'Paid'

            locked_order.save(
                update_fields=['payment_status']
            )

            locked_transaction.status = 'Completed'
            locked_transaction.gateway_status = 'COMPLETE'
            locked_transaction.gateway_reference_id = str(
                status_result.get('ref_id') or ''
            )
            locked_transaction.verified_at = timezone.now()

            if stock_issue:

                # Record payment and flag the order for manual resolution.
                # Do not deduct partial inventory.
                locked_transaction.response_data = {
                    'gateway_response': status_result,
                    'stock_issue': True,
                    'manual_review_required': True,
                }

            else:

                # Deduct stock only after verified payment.
                for item in order_items:

                    product = locked_products[item.product_id]

                    product.stock -= item.quantity

                    product.save(
                        update_fields=['stock']
                    )

                locked_transaction.response_data = status_result

            locked_transaction.save()

    # Show the appropriate customer message.
    if duplicate_payment:
        messages.warning(
            request,
            'This order was already paid. '
            'The additional payment has been recorded '
            'and requires manual review.'
        )

        return redirect('my_orders')

    if stock_issue:
        messages.warning(
            request,
            'Your eSewa payment was successful, but some products '
            'are no longer available. Your payment has been recorded. '
            'Please contact the store for assistance.'
        )

        return redirect('my_orders')

    return redirect(
        'order_success',
        order_id=esewa_transaction.order_id
    )


# =========================================================
# ESEWA FAILURE RETURN
# =========================================================

def esewa_failure(request):

    transaction_uuid = request.GET.get(
        'transaction_uuid'
    )

    if transaction_uuid:

        # A failure redirect alone is not proof that
        # eSewa has definitively failed the transaction.
        EsewaTransaction.objects.filter(
            transaction_uuid=transaction_uuid,
            status='Initiated',
        ).update(
            gateway_status='Failure redirect received'
        )

    messages.warning(
        request,
        'Payment was not completed. '
        'You can check your order and try again.'
    )

    return redirect('my_orders')
