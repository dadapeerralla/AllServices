from django.contrib import admin

from .models import Coupon, CouponRedemption, Wallet, WalletTransaction


class WalletTransactionInline(admin.TabularInline):
    model = WalletTransaction
    extra = 0
    readonly_fields = ('amount', 'kind', 'reason', 'reference', 'created_at')


@admin.register(Wallet)
class WalletAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'balance', 'updated_at')
    search_fields = ('user__username',)
    inlines = [WalletTransactionInline]


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'discount_type', 'value', 'min_amount', 'is_active',
                    'used_count', 'usage_limit', 'valid_until')
    list_filter = ('discount_type', 'is_active')
    search_fields = ('code', 'description')


@admin.register(CouponRedemption)
class CouponRedemptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'coupon', 'user', 'amount_off', 'created_at')
    list_filter = ('coupon',)
    search_fields = ('coupon__code', 'user__username')
