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




class Promotion(models.Model):

    CAMPAIGN_TYPES = [
        ('new_year', 'New Year'),
        ('festive', 'Festive Deals'),
        ('general', 'General Promotion'),
    ]

    title = models.CharField(
        max_length=200
    )

    description = models.TextField(
        blank=True
    )

    campaign_type = models.CharField(
        max_length=20,
        choices=CAMPAIGN_TYPES,
        default='general'
    )

    products = models.ManyToManyField(
        Product,
        related_name='promotions'
    )

    start_date = models.DateField()

    end_date = models.DateField()

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['-created_at']

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.end_date and self.start_date:
            if self.end_date < self.start_date:
                raise ValidationError(
                    "End date cannot be earlier than start date."
                )

    @property
    def is_currently_active(self):
        from django.utils import timezone

        today = timezone.localdate()

        return (
            self.is_active
            and self.start_date <= today
            and self.end_date >= today
        )

    def __str__(self):
        return self.title
