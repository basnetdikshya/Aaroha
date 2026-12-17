
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render

from .models import Purchase, PurchaseItem
from products.models import StockMovement


# =====================================================
# PURCHASE ACCESS CONTROL
# =====================================================

def purchase_access(request):
    if not request.user.is_authenticated:
        return False

    if request.user.is_superuser:
        return True

    profile = getattr(request.user, 'profile', None)

    return profile is not None and profile.role in ['owner', 'staff']


# =====================================================
# HELPERS
# =====================================================

def get_purchase_form_data():
    from suppliers.models import Supplier
    from products.models import Product

    suppliers = Supplier.objects.filter(
        status="Active"
    ).order_by("name")

    products = Product.objects.filter(
        is_available=True
    ).order_by("name")

    return suppliers, products


def parse_purchase_items(post_data):
    """
    Validate parallel form fields:
    product, quantity[], cost_price[].

    Returns (items, total, error).
    """
    product_ids = post_data.getlist("product")
    quantities = post_data.getlist("quantity[]")
    cost_prices = post_data.getlist("cost_price[]")

    if not (len(product_ids) == len(quantities) == len(cost_prices)):
        return [], Decimal("0.00"), (
            "Purchase item fields do not match. Please refresh the form."
        )

    items = []
    total = Decimal("0.00")

    for index, product_id in enumerate(product_ids):
        if not product_id:
            # Ignore a completely empty row.
            if not quantities[index].strip() and not cost_prices[index].strip():
                continue

            return [], Decimal("0.00"), (
                "Please select a product for every completed item row."
            )

        try:
            quantity = int(quantities[index])
            cost_price = Decimal(cost_prices[index])
        except (ValueError, InvalidOperation):
            return [], Decimal("0.00"), (
                "Enter a valid quantity and cost price for every item."
            )

        if quantity <= 0:
            return [], Decimal("0.00"), (
                "Each product quantity must be greater than zero."
            )

        if not cost_price.is_finite() or cost_price < 0:
            return [], Decimal("0.00"), (
                "Cost price must be a valid non-negative amount."
            )

        if cost_price.as_tuple().exponent < -2:
            return [], Decimal("0.00"), (
                "Cost prices can have at most two decimal places."
            )

        items.append({
            "product_id": product_id,
            "quantity": quantity,
            "cost_price": cost_price,
        })

        total += Decimal(quantity) * cost_price

    if not items:
        return [], Decimal("0.00"), (
            "Add at least one valid product to the purchase."
        )

    if total > Decimal("9999999999.99"):
        return [], Decimal("0.00"), (
            "The purchase total exceeds the allowed amount."
        )

    return items, total, None


def resolve_purchase_items(items_data):
    """
    Resolve all products before writing purchase items.
    Reject unavailable or invalid product IDs.
    """
    from products.models import Product

    resolved = []

    for item in items_data:
        product = get_object_or_404(
            Product,
            pk=item["product_id"]
        )

        if not product.is_available:
            raise ValueError(
                f"{product.name} is no longer available."
            )

        resolved.append({
            **item,
            "product": product,
        })

    return resolved

def apply_stock_changes(changes, movement_type="purchase", note=""):
    """
    Apply stock adjustments and record each actual stock movement.
    Must be called inside transaction.atomic().
    """

    from products.models import Product

    combined = {}

    for product, quantity_change in changes:
        combined[product.pk] = (
            combined.get(product.pk, 0) + quantity_change
        )

    products = {
        product.pk: product
        for product in Product.objects.select_for_update()
        .filter(pk__in=sorted(combined))
        .order_by("pk")
    }

    for product_id, quantity_change in combined.items():
        if product_id not in products:
            raise ValueError("A product no longer exists.")

        product = products[product_id]
        old_stock = product.stock
        new_stock = old_stock + quantity_change

        if new_stock < 0:
            raise ValueError(
                f"Cannot remove stock for {product.name}: "
                f"only {old_stock} units are currently available."
            )

        if new_stock > 2147483647:
            raise ValueError(
                f"The resulting stock for {product.name} is too large."
            )

        # No movement is needed when the quantity change is zero.
        if quantity_change == 0:
            continue

        product.stock = new_stock
        product.save(update_fields=["stock"])

        StockMovement.objects.create(
            product=product,
            movement_type=movement_type,
            quantity_change=quantity_change,
            stock_before=old_stock,
            stock_after=new_stock,
            note=note,
        )



def received_stock_changes(purchase, multiplier):
    """
    multiplier=1 adds the purchase quantities.
    multiplier=-1 removes the purchase quantities.
    """
    return [
        (item.product, item.quantity * multiplier)
        for item in purchase.items.select_related("product").all()
    ]


def render_purchase_form(request, template_name, context, error):
    context["error"] = error
    return render(request, template_name, context)


# =====================================================
# PURCHASE LIST
# =====================================================

@login_required
def purchase_list(request):
    if not purchase_access(request):
        return redirect("home")

    purchases = (
        Purchase.objects
        .select_related("supplier")
        .prefetch_related("items")
        .order_by("-purchase_date", "-id")
    )

    search = request.GET.get("search", "").strip()

    if search:
        purchases = purchases.filter(
            Q(supplier__name__icontains=search)
            | Q(supplier__company_name__icontains=search)
        )

    status = request.GET.get("status", "").strip()

    if status in ["Pending", "Received", "Cancelled"]:
        purchases = purchases.filter(status=status)

    # Summary figures use the current search, but not the status filter.
    summary_purchases = (
        Purchase.objects
        .select_related("supplier")
    )

    if search:
        summary_purchases = summary_purchases.filter(
            Q(supplier__name__icontains=search)
            | Q(supplier__company_name__icontains=search)
        )

    total_purchases = summary_purchases.count()
    received_purchases = summary_purchases.filter(
        status="Received"
    ).count()
    pending_purchases = summary_purchases.filter(
        status="Pending"
    ).count()
    cancelled_purchases = summary_purchases.filter(
        status="Cancelled"
    ).count()

    total_amount = summary_purchases.filter(
        status="Received"
    ).aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")

    paginator = Paginator(purchases, 10)
    purchases_page = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "purchases/purchase_list.html",
        {
            "purchases": purchases_page,
            "search": search,
            "selected_status": status,
            "total_purchases": total_purchases,
            "received_purchases": received_purchases,
            "pending_purchases": pending_purchases,
            "cancelled_purchases": cancelled_purchases,
            "total_amount": total_amount,
        },
    )


# =====================================================
# ADD PURCHASE
# =====================================================

@login_required
def add_purchase(request):
    if not purchase_access(request):
        return redirect("home")

    suppliers, products = get_purchase_form_data()
    context = {
        "suppliers": suppliers,
        "products": products,
    }

    if request.method != "POST":
        return render(request, "purchases/add_purchase.html", context)

    supplier_id = request.POST.get("supplier", "").strip()
    purchase_date = request.POST.get("purchase_date", "").strip()
    status = request.POST.get("status", "Pending").strip()
    notes = request.POST.get("notes", "").strip()

    if not supplier_id or not purchase_date:
        return render_purchase_form(
            request, "purchases/add_purchase.html", context,
            "Please select a supplier and purchase date.",
        )

    if status not in ["Pending", "Received", "Cancelled"]:
        return render_purchase_form(
            request, "purchases/add_purchase.html", context,
            "Please select a valid purchase status.",
        )

    from suppliers.models import Supplier

    supplier = get_object_or_404(
        Supplier,
        pk=supplier_id,
        status="Active",
    )

    items_data, total, error = parse_purchase_items(request.POST)

    if error:
        return render_purchase_form(
            request, "purchases/add_purchase.html", context, error
        )

    try:
        resolved_items = resolve_purchase_items(items_data)

        with transaction.atomic():
            purchase = Purchase.objects.create(
                supplier=supplier,
                purchase_date=purchase_date,
                status=status,
                notes=notes,
                total_amount=total,
            )

            PurchaseItem.objects.bulk_create([
                PurchaseItem(
                    purchase=purchase,
                    product=item["product"],
                    quantity=item["quantity"],
                    cost_price=item["cost_price"],
                    subtotal=(
                        Decimal(item["quantity"]) * item["cost_price"]
                    ),
                )
                for item in resolved_items
            ])

            if status == "Received":
                apply_stock_changes([
                    (item["product"], item["quantity"])
                    for item in resolved_items
                ])

    except ValueError as exc:
        return render_purchase_form(
            request, "purchases/add_purchase.html", context, str(exc)
        )

    messages.success(request, f"Purchase #{purchase.pk} was created.")
    return redirect("purchase_detail", pk=purchase.pk)


# =====================================================
# PURCHASE DETAIL
# =====================================================

@login_required
def purchase_detail(request, pk):
    if not purchase_access(request):
        return redirect("home")

    purchase = get_object_or_404(
        Purchase.objects
        .select_related("supplier")
        .prefetch_related("items__product"),
        pk=pk,
    )

    return render(
        request,
        "purchases/purchase_detail.html",
        {"purchase": purchase},
    )


# =====================================================
# EDIT PURCHASE
# =====================================================

@login_required
def edit_purchase(request, pk):
    if not purchase_access(request):
        return redirect("home")

    suppliers, products = get_purchase_form_data()
    context = {
        "suppliers": suppliers,
        "products": products,
    }

    if request.method != "POST":
        purchase = get_object_or_404(
            Purchase.objects
            .select_related("supplier")
            .prefetch_related("items__product"),
            pk=pk,
        )
        context["purchase"] = purchase
        return render(request, "purchases/edit_purchase.html", context)

    supplier_id = request.POST.get("supplier", "").strip()
    purchase_date = request.POST.get("purchase_date", "").strip()
    new_status = request.POST.get("status", "Pending").strip()
    notes = request.POST.get("notes", "").strip()

    if not supplier_id or not purchase_date:
        context["purchase"] = get_object_or_404(Purchase, pk=pk)
        return render_purchase_form(
            request, "purchases/edit_purchase.html", context,
            "Please select a supplier and purchase date.",
        )

    if new_status not in ["Pending", "Received", "Cancelled"]:
        context["purchase"] = get_object_or_404(Purchase, pk=pk)
        return render_purchase_form(
            request, "purchases/edit_purchase.html", context,
            "Please select a valid purchase status.",
        )

    from suppliers.models import Supplier

    supplier = get_object_or_404(
        Supplier,
        pk=supplier_id,
        status="Active",
    )

    items_data, total, error = parse_purchase_items(request.POST)

    if error:
        context["purchase"] = get_object_or_404(Purchase, pk=pk)
        return render_purchase_form(
            request, "purchases/edit_purchase.html", context, error
        )

    try:
        resolved_items = resolve_purchase_items(items_data)

        with transaction.atomic():
            purchase = get_object_or_404(
                Purchase.objects.select_for_update(),
                pk=pk,
            )

            old_items = list(
                purchase.items.select_related("product").all()
            )

            # Remove the stock contribution from the old purchase
            # if it had previously been received.
            changes = []

            if purchase.status == "Received":
                changes.extend(
                    (item.product, -item.quantity)
                    for item in old_items
                )

            # Add the new purchase contribution if the new status
            # is Received.
            if new_status == "Received":
                changes.extend(
                    (item["product"], item["quantity"])
                    for item in resolved_items
                )

            apply_stock_changes(changes)

            purchase.items.all().delete()

            purchase.supplier = supplier
            purchase.purchase_date = purchase_date
            purchase.status = new_status
            purchase.notes = notes
            purchase.total_amount = total
            purchase.save()

            PurchaseItem.objects.bulk_create([
                PurchaseItem(
                    purchase=purchase,
                    product=item["product"],
                    quantity=item["quantity"],
                    cost_price=item["cost_price"],
                    subtotal=(
                        Decimal(item["quantity"]) * item["cost_price"]
                    ),
                )
                for item in resolved_items
            ])

    except ValueError as exc:
        context["purchase"] = get_object_or_404(Purchase, pk=pk)
        return render_purchase_form(
            request, "purchases/edit_purchase.html", context, str(exc)
        )

    messages.success(request, f"Purchase #{purchase.pk} was updated.")
    return redirect("purchase_detail", pk=purchase.pk)

 
# =====================================================
# DELETE PURCHASE
# =====================================================

@login_required
def delete_purchase(request, pk):
    if not purchase_access(request):
        return redirect("home")

    purchase = get_object_or_404(Purchase, pk=pk)

    if request.method != "POST":
        return render(
            request,
            "purchases/delete_purchase.html",
            {"purchase": purchase},
        )

    try:
        with transaction.atomic():
            purchase = get_object_or_404(
                Purchase.objects.select_for_update(),
                pk=pk,
            )

            if purchase.status == "Received":
                apply_stock_changes(
                    received_stock_changes(purchase, -1)
                )

            purchase.delete()

    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("purchase_detail", pk=pk)

    messages.success(request, "Purchase deleted successfully.")
    return redirect("purchase_list")


# =====================================================
# UPDATE PURCHASE STATUS
# =====================================================

@login_required
def update_purchase_status(request, pk):
    if not purchase_access(request):
        return redirect("home")

    if request.method != "POST":
        return redirect("purchase_detail", pk=pk)

    new_status = request.POST.get("status", "").strip()

    if new_status not in ["Pending", "Received", "Cancelled"]:
        messages.error(request, "Please select a valid purchase status.")
        return redirect("purchase_detail", pk=pk)

    try:
        with transaction.atomic():
            purchase = get_object_or_404(
                Purchase.objects.select_for_update(),
                pk=pk,
            )

            old_status = purchase.status

            if old_status != new_status:
                changes = []

                if old_status == "Received":
                    changes.extend(
                        received_stock_changes(purchase, -1)
                    )

                if new_status == "Received":
                    changes.extend(
                        received_stock_changes(purchase, 1)
                    )

                apply_stock_changes(changes)

                purchase.status = new_status
                purchase.save(update_fields=["status", "updated_at"])

    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect("purchase_detail", pk=pk)

    messages.success(request, f"Purchase status changed to {new_status}.")
    return redirect("purchase_detail", pk=pk)
