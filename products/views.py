from itertools import product

from django.shortcuts import render,get_object_or_404,redirect
from .models import Product,StockMovement,Category
from django.contrib.auth.decorators import login_required
from accounts.models import UserProfile





def product_list(request):

    products = Product.objects.filter(is_available=True)

    # Category filtering
    category_id = request.GET.get('category')

    if category_id:
        products = products.filter(category_id=category_id)

    # Product search
    search_query = request.GET.get('q', '').strip()

    if search_query:
        products = products.filter(
            name__icontains=search_query
        )

    return render(
        request,
        'pages/products.html',
        {
            'products': products,
            'search_query': search_query,
        }
    )

def product_detail(request, pk):
    product = get_object_or_404(
        Product,
        pk=pk,
        is_available=True
    )

    return render(
        request,
        'pages/product_detail.html',
        {'product': product}
    )

@login_required
def inventory(request):

    # Superuser can access
    if request.user.is_superuser:
        products = Product.objects.all().order_by('name')

    else:

        # Check user role
        try:
            profile = UserProfile.objects.get(
                user=request.user
            )

        except UserProfile.DoesNotExist:
            return redirect('login')

        # Only owner and staff can access inventory
        if profile.role not in ['owner', 'staff']:
            return redirect('login')

        products = Product.objects.all().order_by('name')

    # Inventory statistics
    total_products = products.count()

    in_stock = products.filter(
        stock__gt=10
    ).count()

    low_stock = products.filter(
        stock__gt=0,
        stock__lte=10
    ).count()

    out_of_stock = products.filter(
        stock=0
    ).count()

    context = {
        'products': products,
        'total_products': total_products,
        'in_stock': in_stock,
        'low_stock': low_stock,
        'out_of_stock': out_of_stock,
    }

    return render(
        request,
        'products/inventory.html',
        context
    )


    # =========================================================
# UPDATE PRODUCT STOCK
# =========================================================


@login_required
def update_stock(request, pk):

    # Superuser can access
    if not request.user.is_superuser:
        try:
            profile = UserProfile.objects.get(
                user=request.user
            )
        except UserProfile.DoesNotExist:
            return redirect('login')

        # Only owner and staff can update stock
        if profile.role not in ['owner', 'staff']:
            return redirect('login')

    # Get selected product
    product = get_object_or_404(Product, pk=pk)

    # Update stock after form submission
    if request.method == 'POST':
        new_stock = request.POST.get('stock', '').strip()

        if new_stock.isdigit():
            from django.db import transaction

            new_stock_value = int(new_stock)
            old_stock_value = product.stock

            if new_stock_value != old_stock_value:
                with transaction.atomic():
                    product.stock = new_stock_value
                    product.save(
                        update_fields=['stock', 'updated_at']
                    )

                    StockMovement.objects.create(
                        product=product,
                        movement_type='manual',
                        quantity_change=(
                            new_stock_value - old_stock_value
                        ),
                        stock_before=old_stock_value,
                        stock_after=new_stock_value,
                        note='Manual stock adjustment',
                    )

            return redirect('inventory')

        error = 'Please enter a valid stock quantity.'

        return render(
            request,
            'products/update_stock.html',
            {
                'product': product,
                'error': error,
            }
        )

    return render(
        request,
        'products/update_stock.html',
        {
            'product': product,
        }
    )

def offers(request):
    products = Product.objects.filter(
        is_available=True,
        stock__gt=0,
        discount_percentage__gt=0
    ).select_related('category').order_by('-discount_percentage', 'name')

    category_id = request.GET.get('category')

    if category_id:
        products = products.filter(category_id=category_id)

    categories = Category.objects.all().order_by('name')

    return render(
        request,
        'pages/offers.html',
        {
            'products': products,
            'categories': categories,
            'selected_category': category_id,
        }
    )