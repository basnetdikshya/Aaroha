
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q
from django.utils import timezone

from accounts.models import UserProfile
from .models import Payment
from .forms import PaymentForm

from django.db.models import Prefetch
from suppliers.models import Supplier
from purchases.models import Purchase
from decimal import Decimal

def owner_required(view_func):
    """
    Allow only superusers and users with the owner role.
    """
    from django.contrib.auth.decorators import user_passes_test

    def is_owner(user):
        if not user.is_authenticated:
            return False

        if user.is_superuser:
            return True

        try:
            return user.profile.role == 'owner'
        except UserProfile.DoesNotExist:
            return False

    return login_required(user_passes_test(
        is_owner,
        login_url='login'
    )(view_func))


@owner_required
def payment_list(request):

    payments = Payment.objects.select_related(
        'supplier',
        'purchase'
    ).order_by('-payment_date', '-id')

    # Search
    search_query = request.GET.get('search', '').strip()

    if search_query:
        payments = payments.filter(
            Q(supplier__name__icontains=search_query) |
            Q(supplier__company_name__icontains=search_query) |
            Q(reference_number__icontains=search_query) |
            Q(purchase__id__icontains=search_query)
        )

    # Filter by payment status
    status_filter = request.GET.get('status', '')

    if status_filter in ['Completed', 'Pending', 'Failed']:
        payments = payments.filter(status=status_filter)

    # Filter by payment method
    method_filter = request.GET.get('method', '')

    if method_filter in [
        'Cash',
        'Bank Transfer',
        'eSewa',
        'Khalti',
        'Cheque'
    ]:
        payments = payments.filter(payment_method=method_filter)

    # Payment statistics
    all_payments = Payment.objects.all()

    completed = all_payments.filter(status='Completed')
    pending = all_payments.filter(status='Pending')
    failed = all_payments.filter(status='Failed')

    total_completed = completed.aggregate(
        total=Sum('amount')
    )['total'] or 0

    total_pending = pending.aggregate(
        total=Sum('amount')
    )['total'] or 0

    total_failed = failed.aggregate(
        total=Sum('amount')
    )['total'] or 0

    context = {
        'payments': payments,
        'search_query': search_query,
        'status_filter': status_filter,
        'method_filter': method_filter,

        'total_payments': all_payments.count(),

        'completed_count': completed.count(),
        'pending_count': pending.count(),
        'failed_count': failed.count(),

        'total_completed': total_completed,
        'total_pending': total_pending,
        'total_failed': total_failed,
    }

    return render(
        request,
        'payments/payment_list.html',
        context
    )



@owner_required
def payment_create(request):

    if request.method == 'POST':
        form = PaymentForm(request.POST)

        if form.is_valid():
            payment = form.save()

            messages.success(
                request,
                f'Payment #{payment.id} added successfully.'
            )

            return redirect('payment_list')

    else:
        form = PaymentForm(initial={
            'payment_date': timezone.localdate(),
            'status': 'Pending',
        })

    return render(
        request,
        'payments/payment_form.html',
        {
            'form': form,
            'page_title': 'Add Supplier Payment',
            'button_text': 'Save Payment',
        }
    )



@owner_required
def payment_edit(request, payment_id):

    payment = get_object_or_404(
        Payment.objects.select_related('supplier', 'purchase'),
        id=payment_id
    )

    if request.method == 'POST':
        form = PaymentForm(
            request.POST,
            instance=payment
        )

        if form.is_valid():
            payment = form.save()

            messages.success(
                request,
                f'Payment #{payment.id} updated successfully.'
            )

            return redirect('payment_list')

    else:
        form = PaymentForm(instance=payment)

    return render(
        request,
        'payments/payment_form.html',
        {
            'form': form,
            'page_title': 'Edit Supplier Payment',
            'button_text': 'Update Payment',
            'payment': payment,
        }
    )





@owner_required
def outstanding_balance_list(request):

    suppliers = Supplier.objects.prefetch_related(
        Prefetch(
            'purchases',
            queryset=Purchase.objects.filter(
                status='Received'
            ).prefetch_related(
                Prefetch(
                    'payments',
                    queryset=Payment.objects.filter(status='Completed')
                )
            )
        )
    ).order_by('name')

    supplier_balances = []

    grand_total_purchase = Decimal('0.00')
    grand_total_paid = Decimal('0.00')
    grand_total_outstanding = Decimal('0.00')

    for supplier in suppliers:

        total_purchase = Decimal('0.00')
        total_paid = Decimal('0.00')

        received_purchase_count = 0

        for purchase in supplier.purchases.all():

            received_purchase_count += 1

            total_purchase += purchase.total_amount

            for payment in purchase.payments.all():
                total_paid += payment.amount

        outstanding = total_purchase - total_paid

        if total_purchase == 0:
            payment_status = 'No Received Purchases'

        elif outstanding <= 0:
            payment_status = 'Paid'

        elif total_paid > 0:
            payment_status = 'Partially Paid'

        else:
            payment_status = 'Unpaid'

        supplier_balances.append({
            'supplier': supplier,
            'purchase_count': received_purchase_count,
            'total_purchase': total_purchase,
            'total_paid': total_paid,
            'outstanding': outstanding,
            'payment_status': payment_status,
        })

        grand_total_purchase += total_purchase
        grand_total_paid += total_paid
        grand_total_outstanding += outstanding

    context = {
        'supplier_balances': supplier_balances,
        'grand_total_purchase': grand_total_purchase,
        'grand_total_paid': grand_total_paid,
        'grand_total_outstanding': grand_total_outstanding,
    }

    return render(
        request,
        'payments/outstanding_balance.html',
        context
    )
