from itertools import product

from django.shortcuts import render,get_object_or_404,redirect
from .models import Product,StockMovement,Category,Promotion
from django.contrib.auth.decorators import login_required
from accounts.models import UserProfile
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.utils.dateparse import parse_date
from functools import wraps
from django.utils import timezone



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

    today = timezone.localdate()

    # Existing discounted products — keep this functionality
    products = Product.objects.filter(
        is_available=True,
        stock__gt=0,
        discount_percentage__gt=0
    ).select_related('category').order_by(
        '-discount_percentage',
        'name'
    )

    category_id = request.GET.get('category')

    if category_id:
        products = products.filter(category_id=category_id)

    categories = Category.objects.all().order_by('name')

    # Currently active New Year campaigns
    new_year_promotions = Promotion.objects.filter(
        is_active=True,
        campaign_type='new_year',
        start_date__lte=today,
        end_date__gte=today
    ).prefetch_related('products')

    # Currently active Festive campaigns
    festive_promotions = Promotion.objects.filter(
        is_active=True,
        campaign_type='festive',
        start_date__lte=today,
        end_date__gte=today
    ).prefetch_related('products')

    return render(
        request,
        'pages/offers.html',
        {
            'products': products,
            'categories': categories,
            'selected_category': category_id,
            'new_year_promotions': new_year_promotions,
            'festive_promotions': festive_promotions,
        }
    )

# =========================================================
# PROMOTION MANAGEMENT
# =========================================================

def staff_owner_required(view_func):

    @wraps(view_func)
    @login_required
    def wrapper(request, *args, **kwargs):

        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)

        try:
            profile = UserProfile.objects.get(user=request.user)
        except UserProfile.DoesNotExist:
            return redirect('login')

        if profile.role not in ['owner', 'staff']:
            return redirect('login')

        return view_func(request, *args, **kwargs)

    return wrapper


# PROMOTION LIST
@staff_owner_required
def promotion_list(request):

    promotions = Promotion.objects.prefetch_related(
        'products'
    ).all()

    return render(
        request,
        'products/promotion_list.html',
        {
            'promotions': promotions,
        }
    )


# CREATE PROMOTION

# CREATE PROMOTION
@staff_owner_required
def create_promotion(request):

    products = Product.objects.filter(
        is_available=True
    ).order_by('name')

    if request.method == 'POST':

        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()

        campaign_type = request.POST.get(
            'campaign_type',
            'general'
        )

        start_date = parse_date(
            request.POST.get('start_date', '')
        )

        end_date = parse_date(
            request.POST.get('end_date', '')
        )

        product_ids = request.POST.getlist('products')

        selected_products = Product.objects.filter(
            pk__in=product_ids,
            is_available=True
        )

        error = None

        if not title:
            error = 'Please enter a promotion title.'

        elif campaign_type not in dict(Promotion.CAMPAIGN_TYPES):
            error = 'Please select a valid campaign type.'

        elif not start_date or not end_date:
            error = 'Please enter valid start and end dates.'

        elif end_date < start_date:
            error = 'End date cannot be earlier than start date.'

        elif not selected_products.exists():
            error = 'Please select at least one product.'

        if error:
            return render(
                request,
                'products/promotion_form.html',
                {
                    'products': products,
                    'error': error,
                    'selected_campaign_type': campaign_type,
                }
            )

        promotion = Promotion(
            title=title,
            description=description,
            campaign_type=campaign_type,
            start_date=start_date,
            end_date=end_date,
            is_active=True,
        )

        try:
            promotion.full_clean()
            promotion.save()
            promotion.products.set(selected_products)

        except ValidationError as e:
            return render(
                request,
                'products/promotion_form.html',
                {
                    'products': products,
                    'error': e.messages,
                    'selected_campaign_type': campaign_type,
                }
            )

        messages.success(
            request,
            'Promotion created successfully.'
        )

        return redirect('promotion_list')

    return render(
        request,
        'products/promotion_form.html',
        {
            'products': products,
        }
    )

# EDIT PROMOTION

# EDIT PROMOTION
@staff_owner_required
def edit_promotion(request, pk):

    promotion = get_object_or_404(
        Promotion,
        pk=pk
    )

    products = Product.objects.filter(
        is_available=True
    ).order_by('name')

    if request.method == 'POST':

        title = request.POST.get('title', '').strip()
        description = request.POST.get('description', '').strip()

        campaign_type = request.POST.get(
            'campaign_type',
            'general'
        )

        start_date = parse_date(
            request.POST.get('start_date', '')
        )

        end_date = parse_date(
            request.POST.get('end_date', '')
        )

        product_ids = request.POST.getlist('products')

        selected_products = Product.objects.filter(
            pk__in=product_ids,
            is_available=True
        )

        error = None

        if not title:
            error = 'Please enter a promotion title.'

        elif campaign_type not in dict(Promotion.CAMPAIGN_TYPES):
            error = 'Please select a valid campaign type.'

        elif not start_date or not end_date:
            error = 'Please enter valid start and end dates.'

        elif end_date < start_date:
            error = 'End date cannot be earlier than start date.'

        elif not selected_products.exists():
            error = 'Please select at least one product.'

        if error:
            return render(
                request,
                'products/promotion_form.html',
                {
                    'promotion': promotion,
                    'products': products,
                    'error': error,
                    'selected_campaign_type': campaign_type,
                }
            )

        promotion.title = title
        promotion.description = description
        promotion.campaign_type = campaign_type
        promotion.start_date = start_date
        promotion.end_date = end_date

        try:
            promotion.full_clean()
            promotion.save()
            promotion.products.set(selected_products)

        except ValidationError as e:
            return render(
                request,
                'products/promotion_form.html',
                {
                    'promotion': promotion,
                    'products': products,
                    'error': e.messages,
                    'selected_campaign_type': campaign_type,
                }
            )

        messages.success(
            request,
            'Promotion updated successfully.'
        )

        return redirect('promotion_list')

    return render(
        request,
        'products/promotion_form.html',
        {
            'promotion': promotion,
            'products': products,
        }
    )



# ACTIVATE / DEACTIVATE PROMOTION
@staff_owner_required
def toggle_promotion(request, pk):

    promotion = get_object_or_404(Promotion, pk=pk)

    if request.method == 'POST':

        promotion.is_active = not promotion.is_active
        promotion.save(update_fields=['is_active', 'updated_at'])

        messages.success(
            request,
            'Promotion status updated successfully.'
        )

    return redirect('promotion_list')