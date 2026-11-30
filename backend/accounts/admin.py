from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils import timezone

from notifications.services import notify

from .models import User, VerificationRequest


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display  = ['username', 'email', 'user_type', 'service_type', 'city',
                     'is_verified', 'is_active']
    list_filter   = ['user_type', 'service_type', 'is_active']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    fieldsets     = UserAdmin.fieldsets + (
        ('ALL SERVICES', {'fields': ('user_type', 'service_type', 'phone', 'city')}),
    )

    @admin.display(boolean=True, description='Verified Provider')
    def is_verified(self, obj):
        if obj.user_type != 'provider':
            return None
        return obj.service_profile_is_verified()


@admin.register(VerificationRequest)
class VerificationRequestAdmin(admin.ModelAdmin):
    list_display = ['provider', 'service', 'status', 'submitted_at', 'reviewed_at']
    list_filter  = ['status']
    search_fields = ['provider__username', 'provider__first_name', 'document_details']
    readonly_fields = ['submitted_at', 'reviewed_at']
    actions = ['approve_requests', 'reject_requests']

    @admin.display(description='Service')
    def service(self, obj):
        return obj.provider.get_service_type_display()

    @admin.action(description='Approve selected verification requests')
    def approve_requests(self, request, queryset):
        flip_verified(queryset, 'approved')

    @admin.action(description='Reject selected verification requests')
    def reject_requests(self, request, queryset):
        flip_verified(queryset, 'rejected')


def flip_verified(queryset, status_value):
    for vr in queryset.filter(status='pending'):
        vr.status = status_value
        vr.reviewed_at = timezone.now()
        vr.save(update_fields=['status', 'reviewed_at'])
        profile = vr.provider.profile_object()
        if status_value == 'approved' and profile:
            profile.is_verified = True
            profile.save(update_fields=['is_verified'])
        notify(
            vr.provider,
            f'Verification {status_value}',
            f'Your provider verification request was {status_value}. Please check your dashboard.',
            category='system',
        )