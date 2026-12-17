
from django import forms
from .models import Payment
from suppliers.models import Supplier
from purchases.models import Purchase


class PaymentForm(forms.ModelForm):

    class Meta:
        model = Payment

        fields = [
            'supplier',
            'purchase',
            'amount',
            'payment_date',
            'payment_method',
            'status',
            'reference_number',
            'notes',
        ]

        widgets = {
            'payment_date': forms.DateInput(
                attrs={'type': 'date', 'class': 'form-control'}
            ),
            'amount': forms.NumberInput(
                attrs={
                    'class': 'form-control',
                    'step': '0.01',
                    'min': '0.01'
                }
            ),
            'reference_number': forms.TextInput(
                attrs={'class': 'form-control'}
            ),
            'notes': forms.Textarea(
                attrs={
                    'class': 'form-control',
                    'rows': 3
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields['supplier'].queryset = Supplier.objects.filter(
            status='Active'
        ).order_by('name')

        self.fields['purchase'].queryset = Purchase.objects.select_related(
            'supplier'
        ).order_by('-purchase_date')

    def clean(self):
        cleaned_data = super().clean()

        supplier = cleaned_data.get('supplier')
        purchase = cleaned_data.get('purchase')
        amount = cleaned_data.get('amount')
        status = cleaned_data.get('status')

        if supplier and purchase:
            if purchase.supplier_id != supplier.id:
                self.add_error(
                    'purchase',
                    'This purchase does not belong to the selected supplier.'
                )

        if amount is not None and amount <= 0:
            self.add_error(
                'amount',
                'Payment amount must be greater than zero.'
            )

        if supplier and purchase and amount and status == 'Completed':
            from django.db.models import Sum
            from decimal import Decimal

            completed_payments = Payment.objects.filter(
                purchase=purchase,
                status='Completed'
            )

            if self.instance.pk:
                completed_payments = completed_payments.exclude(
                    pk=self.instance.pk
                )

            already_paid = completed_payments.aggregate(
                total=Sum('amount')
            )['total'] or Decimal('0.00')

            if already_paid + amount > purchase.total_amount:
                self.add_error(
                    'amount',
                    'Completed payments cannot exceed the purchase amount. '
                    f'Remaining balance: Rs. '
                    f'{purchase.total_amount - already_paid:.2f}'
                )

        return cleaned_data
