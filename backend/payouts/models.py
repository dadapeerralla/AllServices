"""Provider payouts: settlement accounts and withdrawal requests.

A provider's balance is derived (not stored): earnings from paid payments
minus withdrawals that are pending, approved or already paid out.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Sum
from django.utils import timezone

PAYOUT_METHODS = [
    ('upi',  'UPI'),
    ('bank', 'Bank Transfer'),
]

WITHDRAWAL_STATUS = [
    ('pending',  'Pending'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
    ('paid',     'Paid'),
]


class PayoutAccount(models.Model):
    """Where a provider wants to receive money. Managed by the provider."""
    provider = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payout_account',
    )
    method          = models.CharField(max_length=10, choices=PAYOUT_METHODS, default='upi')
    upi_id          = models.CharField(max_length=120, blank=True)
    account_holder  = models.CharField(max_length=120, blank=True)
    account_number  = models.CharField(max_length=40, blank=True)
    ifsc_code       = models.CharField(max_length=20, blank=True)
    is_verified     = models.BooleanField(default=False)
    updated_at      = models.DateTimeField(auto_now=True)

    def __str__(self):
        if self.method == 'upi':
            return f'{self.provider.username} · UPI {self.upi_id}'
        return f'{self.provider.username} · A/C ****{self.account_number[-4:] if self.account_number else ""}'

    def summary(self):
        if self.method == 'upi':
            return self.upi_id
        if self.account_number:
            return f'****{self.account_number[-4:]} ({self.ifsc_code})'
        return ''


class WithdrawalRequest(models.Model):
    provider      = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='withdrawals',
    )
    amount        = models.DecimalField(max_digits=12, decimal_places=2)
    status        = models.CharField(max_length=10, choices=WITHDRAWAL_STATUS, default='pending')
    reference     = models.CharField(max_length=60, blank=True, help_text='UTR / transaction reference')
    admin_comment = models.TextField(blank=True)
    requested_at  = models.DateTimeField(auto_now_add=True)
    processed_at  = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-requested_at']
        indexes = [
            models.Index(fields=['provider', 'status']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return f'Withdrawal #{self.pk} · {self.provider.username} · ₹{self.amount} ({self.status})'

    def set_status(self, status, reference='', comment=''):
        self.status = status
        if reference:
            self.reference = reference
        if comment:
            self.admin_comment = comment
        self.processed_at = timezone.now()
        self.save(update_fields=['status', 'reference', 'admin_comment', 'processed_at'])
        return self


def balance_for(provider):
    """Return the provider's earnings / withdrawal ledger summary."""
    from payments.services import provider_earnings

    earned = provider_earnings(provider)
    qs = WithdrawalRequest.objects.filter(provider=provider)
    withdrawn = qs.filter(status__in=['approved', 'paid']).aggregate(s=Sum('amount'))['s'] or Decimal('0')
    pending = qs.filter(status='pending').aggregate(s=Sum('amount'))['s'] or Decimal('0')
    rejected = qs.filter(status='rejected').aggregate(s=Sum('amount'))['s'] or Decimal('0')
    available = earned - withdrawn - pending
    return {
        'total_earned': earned,
        'total_withdrawn': withdrawn,
        'pending_withdrawal': pending,
        'rejected_total': rejected,
        'available_balance': available,
    }
