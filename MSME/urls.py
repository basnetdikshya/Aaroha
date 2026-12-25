from django.contrib import admin
from django.urls import path, include
from django.shortcuts import render
from accounts import views  
from django.conf import settings
from django.conf.urls.static import static
from products.models import Category
from products.models import Product
from django.contrib import messages
from django.shortcuts import render, redirect
from accounts.models import ContactMessage

def home(request):

    from products.models import Product, Category

    # Available products
    products = Product.objects.filter(
        is_available=True,
        stock__gt=0
    ).order_by('-created_at')[:8]

    # Products with active discounts
    special_offers = Product.objects.filter(
        is_available=True,
        stock__gt=0,
        discount_percentage__gt=0
    ).order_by('-discount_percentage')[:4]

    # All product categories
    categories = Category.objects.all().order_by('name')

    context = {
        'products': products,
        'special_offers': special_offers,
        'categories': categories,
    }

    return render(request, 'index.html', context)


def products(request):

    products = Product.objects.all()

    category_id = request.GET.get('category')

    if category_id:
        products = products.filter(category_id=category_id)

    return render(
        request,
        'pages/products.html',
        {'products': products}
    )


def categories(request):
    # return render(request, 'pages/categories.html')
    categories = Category.objects.all()

    return render(
        request,
        'pages/categories.html',
        {'categories': categories}
    )
def about(request):
    return render(request, 'pages/about.html')



def contact(request):

    if request.method == 'POST':

        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        message = request.POST.get('message', '').strip()

        if not name or not email or not message:

            messages.error(
                request,
                'Please fill in all the fields.'
            )

        else:

            ContactMessage.objects.create(
                name=name,
                email=email,
                message=message
            )

            messages.success(
                request,
                'Your message has been sent successfully! Thank you for contacting AAROHA.'
            )

            return redirect('contact')

    return render(request, 'pages/contact.html')




urlpatterns = [

    path(
        'admin/',
        admin.site.urls
    ),

    path(
        '',
        home,
        name='home'
    ),

    path(
        'accounts/',
        include('accounts.urls')
    ),
    # path('products/', products, name='products'),
    path('products/', include('products.urls')),

    path('categories/', categories, name='categories'),

    path('about/', about, name='about'),

    path('contact/', contact, name='contact'),


    path('cart/', include('cart.urls')),

    path('orders/', include('orders.urls')),

    path( 'suppliers/',include('suppliers.urls')),

    path('purchases/', include('purchases.urls')),

    path('expenses/',include('expenses.urls')),

    path('reports/',include('reports.urls')),

    path('payments/',include('payments.urls')),

]

urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)