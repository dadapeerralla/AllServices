from django.contrib import admin

from .models import PayoutAccount, WithdrawalRequest


@admin.register(PayoutAccount)
class PayoutAccountAdmin(admin.ModelAdmin):
    list_display = ('id', 'provider', 'method', 'summary', 'is_verified', 'updated_at')
    list_filter = ('method', 'is_verified')
    search_fields = ('provider__username', 'upi_id', 'account_number')


@admin.register(WithdrawalRequest)
class WithdrawalRequestAdmin(admin.ModelAdmin):
    list_display = ('id', 'provider', 'amount', 'status', 'reference', 'requested_at', 'processed_at')
    list_filter = ('status', 'requested_at')
    search_fields = ('provider__username', 'reference')
    actions = ('approve_selected', 'reject_selected', 'mark_paid_selected')

    @admin.action(description='Approve selected withdrawals')
    def approve_selected(self, request, queryset):
        self._transition(request, queryset, 'approved')

    @admin.action(description='Reject selected withdrawals')
    def reject_selected(self, request, queryset):
        self._transition(request, queryset, 'rejected')

    @admin.action(description='Mark selected withdrawals as paid')
    def mark_paid_selected(self, request, queryset):
        self._transition(request, queryset, 'paid')

    def _transition(self, request, queryset, status):
        count = 0
        for w in queryset.exclude(status__in=['rejected', 'paid']):
            w.set_status(status)
            count += 1
        self.message_user(request, f'{count} withdrawal(s) marked {status}.')
