
from django import forms
from django.contrib import admin
from .models import Payment


class PaymentAdminForm(forms.ModelForm):

    class Meta:
        model = Payment
        fields = '__all__'

    def clean(self):
        cleaned_data = super().clean()

        supplier = cleaned_data.get('supplier')
        purchase = cleaned_data.get('purchase')

        if supplier and purchase and purchase.supplier_id != supplier.id:
            raise forms.ValidationError(
                "The selected supplier does not match the selected purchase."
            )

        return cleaned_data


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):

    form = PaymentAdminForm

    list_display = (
        'id',
        'supplier',
        'purchase',
        'amount',
        'payment_date',
        'payment_method',
        'status',
    )

    list_filter = (
        'status',
        'payment_method',
        'payment_date',
    )

    search_fields = (
        'supplier__name',
        'supplier__company_name',
        'reference_number',
    )

    ordering = ('-payment_date',)
