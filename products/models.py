from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    def __str__(self):
        return self.name



class Product(models.Model):

    name = models.CharField(max_length=200)

    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products'
    )

    description = models.TextField()

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    # NEW: Product discount percentage
    discount_percentage = models.PositiveIntegerField(
        default=0,
        help_text="Enter discount percentage (0 to 100)."
    )

    unit = models.CharField(
        max_length=50,
        default='piece'
    )

    stock = models.PositiveIntegerField(default=0)

    image = models.ImageField(
        upload_to='products/',
        blank=True,
        null=True
    )

    is_available = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    # NEW: Automatically calculate discounted price
    @property
    def discounted_price(self):
        return self.price - (
            self.price * self.discount_percentage / 100
        )

    def __str__(self):
        return self.name


discount_percentage = models.PositiveIntegerField(default=0)

@property
def discounted_price(self):
    return self.price - (self.price * self.discount_percentage / 100)


class StockMovement(models.Model):
    MOVEMENT_TYPES = [
        ("purchase", "Purchase Received"),
        ("manual", "Manual Adjustment"),
        ("sale", "Sale"),
        ("return", "Return"),
        ("other", "Other"),
    ]

    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="stock_movements",
    )

    movement_type = models.CharField(
        max_length=20,
        choices=MOVEMENT_TYPES,
    )

    quantity_change = models.IntegerField(
        help_text="Positive adds stock; negative removes stock."
    )

    stock_before = models.PositiveIntegerField()
    stock_after = models.PositiveIntegerField()

    note = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return (
            f"{self.product.name}: "
            f"{self.quantity_change:+d} "
            f"({self.movement_type})"
        )


