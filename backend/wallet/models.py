"""Consumer wallet, coupon engine and the redemption ledger.

The wallet is a simple stored-value balance consumers can top up and spend at
checkout. Coupons are flat/percent discounts that can be combined with (but not
stacked on) wallet usage.
"""
from decimal import Decimal

from django.conf import settings
from django.db import models, transaction
from django.db.models import F, Sum
from django.utils import timezone


class InsufficientFunds(ValueError):
    """Raised when a wallet debit would take the balance below zero."""


class Wallet(models.Model):
    user       = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='wallet')
    balance    = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal('0.00'))
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.user.username} · ₹{self.balance}'

    @classmethod
    def get_for(cls, user):
        wallet, _ = cls.objects.get_or_create(user=user)
        return wallet

    def credit(self, amount, reason, reference=''):
        amount = Decimal(amount).quantize(Decimal('0.01'))
        if amount <= 0:
            raise ValueError('Credit amount must be positive.')
        # Atomic increment avoids lost updates under concurrent requests.
        with transaction.atomic():
            Wallet.objects.filter(pk=self.pk).update(
                balance=F('balance') + amount, updated_at=timezone.now())
            WalletTransaction.objects.create(
                wallet=self, amount=amount, kind='credit', reason=reason, reference=reference)
        self.refresh_from_db(fields=['balance'])
        return self.balance

    def debit(self, amount, reason, reference=''):
        amount = Decimal(amount).quantize(Decimal('0.01'))
        if amount <= 0:
            raise ValueError('Debit amount must be positive.')
        with transaction.atomic():
            # Lock the row so the balance check and decrement are race-free.
            locked = Wallet.objects.select_for_update().get(pk=self.pk)
            if locked.balance < amount:
                raise InsufficientFunds('Insufficient wallet balance.')
            Wallet.objects.filter(pk=self.pk).update(
                balance=F('balance') - amount, updated_at=timezone.now())
            WalletTransaction.objects.create(
                wallet=self, amount=amount, kind='debit', reason=reason, reference=reference)
        self.refresh_from_db(fields=['balance'])
        return self.balance


class WalletTransaction(models.Model):
    KIND = [('credit', 'Credit'), ('debit', 'Debit')]

    wallet    = models.ForeignKey(Wallet, on_delete=models.CASCADE, related_name='transactions')
    amount    = models.DecimalField(max_digits=12, decimal_places=2)
    kind      = models.CharField(max_length=6, choices=KIND)
    reason    = models.CharField(max_length=80)
    reference = models.CharField(max_length=80, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.kind} ₹{self.amount} — {self.reason}'


class Coupon(models.Model):
    TYPE = [('percent', 'Percent'), ('flat', 'Flat')]

    code           = models.CharField(max_length=40, unique=True)
    description    = models.CharField(max_length=200, blank=True)
    discount_type  = models.CharField(max_length=10, choices=TYPE, default='percent')
    value          = models.DecimalField(max_digits=8, decimal_places=2)
    min_amount     = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    max_discount   = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    is_active      = models.BooleanField(default=True)
    valid_from     = models.DateTimeField(null=True, blank=True)
    valid_until    = models.DateTimeField(null=True, blank=True)
    usage_limit    = models.PositiveIntegerField(null=True, blank=True, help_text='Total uses; blank = unlimited')
    per_user_limit = models.PositiveIntegerField(default=1)
    used_count     = models.PositiveIntegerField(default=0)
    created_at     = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.code

    def is_currently_valid(self):
        now = timezone.now()
        if not self.is_active:
            return False
        if self.valid_from and now < self.valid_from:
            return False
        if self.valid_until and now > self.valid_until:
            return False
        if self.usage_limit is not None and self.used_count >= self.usage_limit:
            return False
        return True


class CouponRedemption(models.Model):
    coupon    = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='redemptions')
    user      = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coupon_redemptions')
    payment   = models.ForeignKey('payments.Payment', on_delete=models.SET_NULL, null=True, blank=True,
                                  related_name='coupon_redemptions')
    amount_off = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=['coupon', 'user'])]


def get_wallet_balance(user):
    wallet = Wallet.objects.filter(user=user).first()
    return wallet.balance if wallet else Decimal('0.00')


def evaluate_coupon(code, amount, user):
    """Return (discount, coupon, error_message). discount is 0 when invalid/absent."""
    from .models import Coupon, CouponRedemption

    if not code:
        return Decimal('0.00'), None, ''
    try:
        coupon = Coupon.objects.get(code__iexact=code)
    except Coupon.DoesNotExist:
        return Decimal('0.00'), None, 'Invalid coupon code.'
    if not coupon.is_currently_valid():
        return Decimal('0.00'), None, 'This coupon is not currently valid.'
    already = CouponRedemption.objects.filter(coupon=coupon, user=user).count()
    if already >= coupon.per_user_limit:
        return Decimal('0.00'), None, 'You have already used this coupon.'
    if amount < coupon.min_amount:
        return Decimal('0.00'), None, f'Spend at least ₹{coupon.min_amount} to use this coupon.'
    if coupon.discount_type == 'percent':
        discount = amount * coupon.value / Decimal('100')
    else:
        discount = coupon.value
    if coupon.max_discount is not None:
        discount = min(discount, coupon.max_discount)
    discount = min(discount, amount).quantize(Decimal('0.01'))
    return discount, coupon, ''
