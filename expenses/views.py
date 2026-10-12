from django.contrib.auth.decorators import login_required
from django.contrib.auth import logout
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Sum

from .models import Expense
from accounts.models import UserProfile


def expense_access(request):

    if request.user.is_superuser:
        return True

    try:
        profile = UserProfile.objects.get(
            user=request.user
        )

    except UserProfile.DoesNotExist:
        logout(request)
        return False

    if profile.role not in ['owner', 'staff']:
        return False

    return True


@login_required
def expense_list(request):

    if not expense_access(request):

        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

            if profile.role == 'customer':
                return redirect('customer_dashboard')

            if profile.role == 'supplier':
                return redirect('supplier_dashboard')

            if profile.role == 'rider':
                return redirect('rider_dashboard')

        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

    expenses = Expense.objects.all().order_by(
        '-date',
        '-created_at'
    )

    search_query = request.GET.get(
        'search',
        ''
    ).strip()

    if search_query:

        expenses = expenses.filter(
            Q(description__icontains=search_query) |
            Q(category__icontains=search_query)
        )

    category_filter = request.GET.get(
        'category',
        ''
    ).strip()

    if category_filter:

        expenses = expenses.filter(
            category=category_filter
        )

    total_expenses = expenses.aggregate(
        total=Sum('amount')
    )['total'] or 0

    context = {
        'expenses': expenses,
        'search_query': search_query,
        'category_filter': category_filter,
        'total_expenses': total_expenses,
        'categories': Expense.CATEGORY_CHOICES,
    }

    return render(
        request,
        'expenses/expense_list.html',
        context
    )


@login_required
def add_expense(request):

    if not expense_access(request):

        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

            if profile.role == 'customer':
                return redirect('customer_dashboard')

            if profile.role == 'supplier':
                return redirect('supplier_dashboard')

            if profile.role == 'rider':
                return redirect('rider_dashboard')

        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

    if request.method == 'POST':

        date = request.POST.get(
            'date',
            ''
        )

        category = request.POST.get(
            'category',
            ''
        )

        description = request.POST.get(
            'description',
            ''
        ).strip()

        amount = request.POST.get(
            'amount',
            ''
        )

        payment_method = request.POST.get(
            'payment_method',
            'Cash'
        )

        if not date or not category or not amount:

            return render(
                request,
                'expenses/add_expense.html',
                {
                    'error': 'Date, category and amount are required.',
                    'date': date,
                    'category': category,
                    'description': description,
                    'amount': amount,
                    'payment_method': payment_method,
                    'categories': Expense.CATEGORY_CHOICES,
                    'payment_methods': Expense.PAYMENT_METHOD_CHOICES,
                }
            )

        Expense.objects.create(
            date=date,
            category=category,
            description=description,
            amount=amount,
            payment_method=payment_method,
            created_by=request.user
        )

        return redirect(
            'expense_list'
        )

    return render(
        request,
        'expenses/add_expense.html',
        {
            'categories': Expense.CATEGORY_CHOICES,
            'payment_methods': Expense.PAYMENT_METHOD_CHOICES,
        }
    )


@login_required
def expense_detail(request, expense_id):

    if not expense_access(request):

        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

            return redirect_user_by_role(
                profile.role
            )

        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

    expense = get_object_or_404(
        Expense,
        id=expense_id
    )

    return render(
        request,
        'expenses/expense_detail.html',
        {
            'expense': expense
        }
    )


@login_required
def edit_expense(request, expense_id):

    if not expense_access(request):

        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

            return redirect_user_by_role(
                profile.role
            )

        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

    expense = get_object_or_404(
        Expense,
        id=expense_id
    )

    if request.method == 'POST':

        expense.date = request.POST.get(
            'date'
        )

        expense.category = request.POST.get(
            'category'
        )

        expense.description = request.POST.get(
            'description',
            ''
        ).strip()

        expense.amount = request.POST.get(
            'amount'
        )

        expense.payment_method = request.POST.get(
            'payment_method'
        )

        expense.save()

        return redirect(
            'expense_detail',
            expense_id=expense.id
        )

    return render(
        request,
        'expenses/edit_expense.html',
        {
            'expense': expense,
            'categories': Expense.CATEGORY_CHOICES,
            'payment_methods': Expense.PAYMENT_METHOD_CHOICES,
        }
    )


@login_required
def delete_expense(request, expense_id):

    if not expense_access(request):

        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

            return redirect_user_by_role(
                profile.role
            )

        except UserProfile.DoesNotExist:
            logout(request)
            return redirect('login')

    expense = get_object_or_404(
        Expense,
        id=expense_id
    )

    if request.method == 'POST':

        expense.delete()

        return redirect(
            'expense_list'
        )

    return render(
        request,
        'expenses/delete_expense.html',
        {
            'expense': expense
        }
    )