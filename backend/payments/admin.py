from django.contrib import admin
from .models import Payment


def mark_paid(modeladmin, request, queryset):
    queryset.update(status='paid')
mark_paid.short_description = 'Mark selected payments as paid'


def mark_refunded(modeladmin, request, queryset):
    queryset.update(status='refunded')
mark_refunded.short_description = 'Mark selected payments as refunded'


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ['invoice_number', 'consumer', 'amount', 'platform_fee', 'provider_payout',
                    'status', 'method', 'gateway', 'created_at']
    list_filter = ['status', 'method', 'gateway']
    search_fields = ['invoice_number', 'consumer__username', 'gateway_order_id', 'gateway_payment_id']
    readonly_fields = ['invoice_number', 'created_at', 'updated_at', 'paid_at']
    actions = [mark_paid, mark_refunded]