import csv
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.db.models import Sum
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import models
from orders.models import Order
from products.models import Product
from expenses.models import Expense
from purchases.models import Purchase



@login_required
def reports_dashboard(request):

    # -----------------------------------
    # DATE FILTER VALUES
    # -----------------------------------

    period = request.GET.get(
        'period',
        'all'
    )

    start_date = request.GET.get(
        'start_date',
        ''
    )

    end_date = request.GET.get(
        'end_date',
        ''
    )

    today = timezone.localdate()


    # -----------------------------------
    # BASE QUERYSETS
    # -----------------------------------

    orders = Order.objects.all()

    purchases = Purchase.objects.all()

    expenses = Expense.objects.all()


    # -----------------------------------
    # TODAY
    # -----------------------------------

    if period == 'today':

        orders = orders.filter(
            created_at__date=today
        )

        purchases = purchases.filter(
            purchase_date=today
        )

        expenses = expenses.filter(
            date=today
        )


    # -----------------------------------
    # THIS MONTH
    # -----------------------------------

    elif period == 'month':

        orders = orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

        purchases = purchases.filter(
            purchase_date__year=today.year,
            purchase_date__month=today.month
        )

        expenses = expenses.filter(
            date__year=today.year,
            date__month=today.month
        )


    # -----------------------------------
    # THIS YEAR
    # -----------------------------------

    elif period == 'year':

        orders = orders.filter(
            created_at__year=today.year
        )

        purchases = purchases.filter(
            purchase_date__year=today.year
        )

        expenses = expenses.filter(
            date__year=today.year
        )


    # -----------------------------------
    # CUSTOM DATE RANGE
    # -----------------------------------

    elif period == 'custom' and start_date and end_date:

        orders = orders.filter(
            created_at__date__range=[
                start_date,
                end_date
            ]
        )

        purchases = purchases.filter(
            purchase_date__range=[
                start_date,
                end_date
            ]
        )

        expenses = expenses.filter(
            date__range=[
                start_date,
                end_date
            ]
        )


    # -----------------------------------
    # TOTAL SALES
    # -----------------------------------

    total_sales = orders.filter(
        status='Delivered'
    ).aggregate(
        total=Sum('total_amount')
    )['total'] or 0


    # -----------------------------------
    # TOTAL PURCHASES
    # -----------------------------------

    total_purchases = purchases.aggregate(
        total=Sum('total_amount')
    )['total'] or 0


    # -----------------------------------
    # TOTAL EXPENSES
    # -----------------------------------

    total_expenses = expenses.aggregate(
        total=Sum('amount')
    )['total'] or 0


    # -----------------------------------
    # PROFIT
    # -----------------------------------

    total_profit = (
        total_sales
        - total_purchases
        - total_expenses
    )


    # -----------------------------------
    # TOTAL ORDERS
    # -----------------------------------

    total_orders = orders.count()


    # -----------------------------------
    # TOTAL CUSTOMERS
    # -----------------------------------

    total_customers = User.objects.filter(
        profile__role='customer'
    ).count()


    # -----------------------------------
    # TOTAL PRODUCTS
    # -----------------------------------

    total_products = Product.objects.count()


    # -----------------------------------
    # CONTEXT
    # -----------------------------------

    context = {

        'total_sales': total_sales,

        'total_purchases': total_purchases,

        'total_expenses': total_expenses,

        'total_profit': total_profit,

        'total_orders': total_orders,

        'total_customers': total_customers,

        'total_products': total_products,

        'period': period,

        'start_date': start_date,

        'end_date': end_date,

    }


    return render(
        request,
        'reports/reports_dashboard.html',
        context
    )


@login_required
def sales_report(request):

    from django.utils import timezone

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    sales = Order.objects.filter(
        status='Delivered'
    )

    if period == 'today':
        sales = sales.filter(
            created_at__date=today
        )

    elif period == 'month':
        sales = sales.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

    elif period == 'year':
        sales = sales.filter(
            created_at__year=today.year
        )

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            sales = sales.filter(
                created_at__date__range=[start_date, end_date]
            )

    sales = sales.order_by('-created_at')

    total_sales = sales.aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    total_orders = sales.count()

    average_order = (
        total_sales / total_orders
        if total_orders else 0
    )

    context = {
        'sales': sales,
        'total_sales': total_sales,
        'total_orders': total_orders,
        'average_order': average_order,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
    }

    return render(
        request,
        'reports/sales_report.html',
        context
    )



@login_required
def order_report(request):

    from django.utils import timezone

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    # Get all orders
    orders = Order.objects.all()

    # Date filters
    if period == 'today':
        orders = orders.filter(
            created_at__date=today
        )

    elif period == 'month':
        orders = orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

    elif period == 'year':
        orders = orders.filter(
            created_at__year=today.year
        )

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            orders = orders.filter(
                created_at__date__range=[
                    start_date,
                    end_date
                ]
            )

    # Order totals by status
    total_orders = orders.count()

    pending_orders = orders.filter(
        status='Pending'
    ).count()

    confirmed_orders = orders.filter(
        status='Confirmed'
    ).count()

    processing_orders = orders.filter(
        status='Processing'
    ).count()

    shipped_orders = orders.filter(
        status='Shipped'
    ).count()

    delivered_orders = orders.filter(
        status='Delivered'
    ).count()

    cancelled_orders = orders.filter(
        status='Cancelled'
    ).count()

    # Latest orders first
    orders = orders.order_by('-created_at')

    context = {
        'orders': orders,
        'total_orders': total_orders,
        'pending_orders': pending_orders,
        'confirmed_orders': confirmed_orders,
        'processing_orders': processing_orders,
        'shipped_orders': shipped_orders,
        'delivered_orders': delivered_orders,
        'cancelled_orders': cancelled_orders,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
    }

    return render(
        request,
        'reports/order_report.html',
        context
    )



@login_required
def inventory_report(request):
    from django.db.models import Sum
    from products.models import Product

    products = Product.objects.all().order_by('name')

    total_products = products.count()
    total_stock = products.aggregate(
        total=Sum('stock')
    )['total'] or 0

    low_stock_products = products.filter(
        stock__lte=10
    ).order_by('stock', 'name')

    out_of_stock_products = products.filter(stock=0)

    context = {
        'products': products,
        'total_products': total_products,
        'total_stock': total_stock,
        'low_stock_products': low_stock_products,
        'low_stock_count': low_stock_products.count(),
        'out_of_stock_count': out_of_stock_products.count(),
    }

    return render(
        request,
        'reports/inventory_report.html',
        context
    )



@login_required
def purchase_report(request):
    from django.db.models import Sum
    from django.utils import timezone
    from purchases.models import Purchase

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    purchases = Purchase.objects.all()

    # Date filters
    if period == 'today':
        purchases = purchases.filter(purchase_date=today)

    elif period == 'month':
        purchases = purchases.filter(
            purchase_date__year=today.year,
            purchase_date__month=today.month
        )

    elif period == 'year':
        purchases = purchases.filter(
            purchase_date__year=today.year
        )

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            purchases = purchases.filter(
                purchase_date__range=[start_date, end_date]
            )

    purchases = purchases.order_by('-purchase_date')

    total_purchases = purchases.aggregate(
        total=Sum('total_amount')
    )['total'] or 0

    total_purchase_records = purchases.count()

    context = {
        'purchases': purchases,
        'total_purchases': total_purchases,
        'total_purchase_records': total_purchase_records,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
    }

    return render(
        request,
        'reports/purchase_report.html',
        context
    )



@login_required
def expense_report(request):
    from django.db.models import Sum, Count
    from django.utils import timezone
    from expenses.models import Expense

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    expenses = Expense.objects.all()

    # Filter expenses by date
    if period == 'today':
        expenses = expenses.filter(date=today)

    elif period == 'month':
        expenses = expenses.filter(
            date__year=today.year,
            date__month=today.month
        )

    elif period == 'year':
        expenses = expenses.filter(
            date__year=today.year
        )

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            expenses = expenses.filter(
                date__range=[start_date, end_date]
            )

    expenses = expenses.order_by('-date', '-id')

    # Calculate total expenses
    total_expenses = expenses.aggregate(
        total=Sum('amount')
    )['total'] or 0

    total_expense_records = expenses.count()

    # Calculate totals for each category
    category_totals = (
        expenses.values('category')
        .annotate(
            total=Sum('amount'),
            count=Count('id')
        )
        .order_by('category')
    )

    context = {
        'expenses': expenses,
        'total_expenses': total_expenses,
        'total_expense_records': total_expense_records,
        'category_totals': category_totals,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
    }

    return render(
        request,
        'reports/expense_report.html',
        context
    )



@login_required
def customer_report(request):
    from django.db.models import Sum, Count
    from django.contrib.auth.models import User
    from django.utils import timezone
    from orders.models import Order

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    # Get registered customer accounts
    customers = User.objects.filter(
        profile__role='customer'
    ).annotate(
        total_orders=Count('orders', distinct=True),
        total_spent=Sum(
            'orders__total_amount',
            filter=models.Q(orders__status='Delivered')
        )
    ).order_by('username')

    # Filter orders by date for report totals
    orders = Order.objects.filter(
        user__profile__role='customer'
    )

    if period == 'today':
        orders = orders.filter(created_at__date=today)

    elif period == 'month':
        orders = orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

    elif period == 'year':
        orders = orders.filter(created_at__year=today.year)

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            orders = orders.filter(
                created_at__date__range=[start_date, end_date]
            )

    # Build customer statistics from the filtered orders
    customer_stats = orders.values(
        'user_id',
        'user__username',
        'user__first_name',
        'user__last_name',
        'user__email'
    ).annotate(
        total_orders=Count('id'),
        total_spent=Sum(
            'total_amount',
            filter=models.Q(status='Delivered')
        )
    ).order_by('user__username')

    context = {
        'customers': customers,
        'customer_stats': customer_stats,
        'total_customers': customers.count(),
        'total_orders': orders.count(),
        'total_spent': orders.filter(
            status='Delivered'
        ).aggregate(total=Sum('total_amount'))['total'] or 0,
        'period': period,
        'start_date': start_date,
        'end_date': end_date,
    }

    return render(
        request,
        'reports/customer_report.html',
        context
    )




@login_required
def export_customer_report(request):
    import csv
    from django.http import HttpResponse
    from django.contrib.auth.models import User
    from django.db.models import Count, Sum, Q
    from django.utils import timezone
    from orders.models import Order

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    today = timezone.localdate()

    # Prepare CSV response
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="customer_report.csv"'
    )

    writer = csv.writer(response)
    writer.writerow([
        'Username',
        'Customer Name',
        'Email',
        'Orders in Selected Period',
        'Delivered Sales (Rs.)',
    ])

    # Get customer accounts
    customers = User.objects.filter(
        profile__role='customer'
    ).annotate(
        total_orders=Count(
            'orders',
            filter=Q(orders__status__isnull=False),
            distinct=True
        ),
    ).order_by('username')

    # Apply selected date range to each customer's orders
    for customer in customers:
        orders = Order.objects.filter(user=customer)

        if period == 'today':
            orders = orders.filter(created_at__date=today)

        elif period == 'month':
            orders = orders.filter(
                created_at__year=today.year,
                created_at__month=today.month
            )

        elif period == 'year':
            orders = orders.filter(created_at__year=today.year)

        elif period == 'custom' and start_date and end_date:
            if start_date <= end_date:
                orders = orders.filter(
                    created_at__date__range=[start_date, end_date]
                )
            else:
                orders = orders.none()

        total_orders = orders.count()

        delivered_sales = orders.filter(
            status='Delivered'
        ).aggregate(total=Sum('total_amount'))['total'] or 0

        full_name = (
            f'{customer.first_name} {customer.last_name}'.strip()
            or customer.username
        )

        writer.writerow([
            customer.username,
            full_name,
            customer.email or 'Not provided',
            total_orders,
            delivered_sales,
        ])

    return response



@login_required
def export_sales_report(request):
    import csv
    from django.http import HttpResponse
    from django.db.models import Sum
    from orders.models import Order
    from django.utils import timezone

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    today = timezone.localdate()

    orders = Order.objects.filter(status='Delivered').order_by('-created_at')

    if period == 'today':
        orders = orders.filter(created_at__date=today)

    elif period == 'month':
        orders = orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

    elif period == 'year':
        orders = orders.filter(created_at__year=today.year)

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            orders = orders.filter(
                created_at__date__range=[start_date, end_date]
            )
        else:
            orders = orders.none()

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="sales_report.csv"'
    )

    writer = csv.writer(response)
    writer.writerow([
        'Order ID',
        'Customer Name',
        'Order Date',
        'Status',
        'Sales Amount (Rs.)',
    ])

    for order in orders:
        writer.writerow([
            order.id,
            order.customer_name,
            order.created_at.strftime('%d-%m-%Y %H:%M'),
            order.status,
            order.total_amount,
        ])

    return response



@login_required
def export_order_report(request):
    import csv
    from django.http import HttpResponse
    from orders.models import Order
    from django.utils import timezone

    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')
    today = timezone.localdate()

    orders = Order.objects.all().order_by('-created_at')

    if period == 'today':
        orders = orders.filter(created_at__date=today)

    elif period == 'month':
        orders = orders.filter(
            created_at__year=today.year,
            created_at__month=today.month
        )

    elif period == 'year':
        orders = orders.filter(created_at__year=today.year)

    elif period == 'custom' and start_date and end_date:
        if start_date <= end_date:
            orders = orders.filter(
                created_at__date__range=[start_date, end_date]
            )
        else:
            orders = orders.none()

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="order_report.csv"'
    )

    writer = csv.writer(response)
    writer.writerow([
        'Order ID',
        'Customer Name',
        'Phone',
        'Address',
        'City',
        'Order Date',
        'Status',
        'Total Amount (Rs.)',
    ])

    for order in orders:
        writer.writerow([
            order.id,
            order.customer_name,
            order.phone,
            order.address,
            order.city,
          order.created_at.strftime('%d-%m-%Y %H:%M'),
            order.status,
            order.total_amount,
        ])

    return response



@login_required
def export_inventory_report(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="inventory_report.csv"'
    )

    writer = csv.writer(response)
    writer.writerow([
        'Product ID',
        'Product Name',
        'Category',
        'Price (Rs.)',
        'Current Stock',
        'Availability',
    ])

    products = Product.objects.all().select_related(
        'category'
    ).order_by('name')

    for product in products:
        writer.writerow([
            product.id,
            product.name,
            product.category.name if product.category else '',
            product.price,
            product.stock,
            'Out of Stock' if product.stock == 0
            else 'Low Stock' if product.stock <= 10
            else 'In Stock',
        ])

    return response




@login_required
def export_purchase_report(request):
    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    purchases = Purchase.objects.select_related(
        'supplier'
    ).prefetch_related(
        'items__product'
    )

    # Apply the selected date filter
    if period == 'today':
        purchases = purchases.filter(
            purchase_date=today
        )

    elif period == 'month':
        purchases = purchases.filter(
            purchase_date__year=today.year,
            purchase_date__month=today.month
        )

    elif period == 'year':
        purchases = purchases.filter(
            purchase_date__year=today.year
        )

    elif period == 'custom':
        if start_date and end_date and start_date <= end_date:
            purchases = purchases.filter(
                purchase_date__range=[start_date, end_date]
            )
        else:
            purchases = purchases.none()

    purchases = purchases.order_by(
        '-purchase_date', '-id'
    )

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="purchase_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Purchase ID',
        'Supplier',
        'Purchase Date',
        'Status',
        'Product',
        'Quantity',
        'Cost Price (Rs.)',
        'Subtotal (Rs.)',
        'Purchase Total (Rs.)',
        'Notes',
    ])

    for purchase in purchases:
        items = purchase.items.all()

        if items.exists():
            for item in items:
                writer.writerow([
                    purchase.id,
                    purchase.supplier,
                    purchase.purchase_date.strftime('%d-%m-%Y'),
                    purchase.status,
                    item.product.name,
                    item.quantity,
                    item.cost_price,
                    item.subtotal,
                    purchase.total_amount,
                    purchase.notes,
                ])
        else:
            writer.writerow([
                purchase.id,
                purchase.supplier,
                purchase.purchase_date.strftime('%d-%m-%Y'),
                purchase.status,
                '',
                '',
                '',
                '',
                purchase.total_amount,
                purchase.notes,
            ])

    return response




@login_required
def export_expense_report(request):
    period = request.GET.get('period', 'all')
    start_date = request.GET.get('start_date', '')
    end_date = request.GET.get('end_date', '')

    today = timezone.localdate()

    expenses = Expense.objects.select_related(
        'created_by'
    )

    # Apply selected date filters
    if period == 'today':
        expenses = expenses.filter(
            date=today
        )

    elif period == 'month':
        expenses = expenses.filter(
            date__year=today.year,
            date__month=today.month
        )

    elif period == 'year':
        expenses = expenses.filter(
            date__year=today.year
        )

    elif period == 'custom':
        if start_date and end_date and start_date <= end_date:
            expenses = expenses.filter(
                date__range=[start_date, end_date]
            )
        else:
            expenses = expenses.none()

    expenses = expenses.order_by('-date', '-id')

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = (
        'attachment; filename="expense_report.csv"'
    )

    writer = csv.writer(response)

    writer.writerow([
        'Expense ID',
        'Date',
        'Category',
        'Description',
        'Amount (Rs.)',
        'Payment Method',
        'Created By',
    ])

    for expense in expenses:
        writer.writerow([
            expense.id,
            expense.date.strftime('%d-%m-%Y'),
            expense.category,
            expense.description,
            expense.amount,
            expense.payment_method,
            expense.created_by.username
            if expense.created_by else '',
        ])

    return response
