"""Payments & monetization for the All Services platform.

Each booking (across any of the 6 service apps) can be paid through the
platform. A PlatformFee is taken on every successful payment and the rest is
the provider's payout. Payments are linked to any Booking model via a
GenericForeignKey, keeping the service apps decoupled.
"""
from datetime import date

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models
from django.utils import timezone
from django.utils.html import escape

PAYMENT_METHODS = [
    ('upi',        'UPI'),
    ('card',       'Card'),
    ('netbanking', 'Net Banking'),
    ('wallet',     'Wallet'),
    ('cash',       'Cash on Service'),
]

PAYMENT_STATUS = [
    ('pending',   'Pending'),
    ('paid',      'Paid'),
    ('failed',    'Failed'),
    ('refunded',  'Refunded'),
]

# service key -> (app_label, booking model name)
BOOKING_MODEL_MAP = {
    'drivers':      ('drivers',      'DriverBooking'),
    'barbers':      ('barbers',      'BarberBooking'),
    'carpenters':   ('carpenters',   'CarpenterBooking'),
    'electricians': ('electricians', 'ElectricianBooking'),
    'lawyers':      ('lawyers',      'LegalConsultation'),
    'labourers':    ('labourers',    'LabourBooking'),
}


def resolve_booking(booking_type, booking_id):
    entry = BOOKING_MODEL_MAP.get(booking_type)
    if not entry:
        return None
    from django.apps import apps
    try:
        model = apps.get_model(*entry)
    except LookupError:
        return None
    return model.objects.filter(pk=booking_id).first()


class Payment(models.Model):
    consumer = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='payments',
    )
    # Denormalised provider, populated from the booking so payouts/analytics can
    # query by provider directly instead of resolving the GenericFK row-by-row.
    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='provider_payments',
    )
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id    = models.PositiveIntegerField()
    booking      = GenericForeignKey('content_type', 'object_id')

    amount         = models.DecimalField(max_digits=10, decimal_places=2)
    platform_fee   = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    provider_payout = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    coupon_discount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    wallet_used    = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    status           = models.CharField(max_length=15, choices=PAYMENT_STATUS, default='pending')
    method           = models.CharField(max_length=15, choices=PAYMENT_METHODS, default='upi')
    gateway          = models.CharField(max_length=20, default='mock')
    gateway_order_id = models.CharField(max_length=100, blank=True)
    gateway_payment_id = models.CharField(max_length=100, blank=True)

    invoice_number = models.CharField(max_length=40, unique=True, editable=False)
    notes          = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at    = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'Payment #{self.invoice_number} — {self.get_status_display()}: ₹{self.amount}'

    def save(self, *args, **kwargs):
        if not self.invoice_number:
            self.invoice_number = f'AS-{date.today():%Y%m%d}-{str(self._next_seq()).zfill(4)}'
        if not self.gateway:
            self.gateway = settings.GATEWAY_MODE
        # Keep the denormalised provider in sync on first save.
        if not self.provider_id and self.content_type_id and self.object_id:
            from .services import booking_provider
            self.provider = booking_provider(self.booking)
        super().save(*args, **kwargs)

    def _next_seq(self):
        from django.db.models import Max
        return (Payment.objects.aggregate(m=Max('id'))['m'] or 0) + 1

    @property
    def gateway_amount(self):
        """The portion settled through the gateway (gross less coupon & wallet)."""
        return (self.amount or 0) - (self.coupon_discount or 0) - (self.wallet_used or 0)

    def mark_paid(self, method=None, gateway_payment_id=None, notes=''):
        if self.status == 'paid':
            return self
        self.status = 'paid'
        self.paid_at = timezone.now()
        if method:
            self.method = method
        if gateway_payment_id:
            self.gateway_payment_id = gateway_payment_id
        if notes:
            self.notes = notes
        self.save(update_fields=['status', 'paid_at', 'method', 'gateway_payment_id', 'notes', 'updated_at'])
        return self

    def refund(self, notes=''):
        if self.status != 'paid':
            return self
        self.status = 'refunded'
        if notes:
            self.notes = notes
        self.save(update_fields=['status', 'notes', 'updated_at'])
        self._release_discounts()
        return self

    def _release_discounts(self):
        """On refund, return any wallet funds and release the coupon redemption."""
        if self.wallet_used and self.wallet_used > 0:
            from wallet.models import Wallet
            Wallet.get_for(self.consumer).credit(
                self.wallet_used, reason='Refund', reference=self.invoice_number)
        try:
            from wallet.models import Coupon, CouponRedemption
            redemption = CouponRedemption.objects.filter(payment=self).first()
            if redemption is not None:
                coupon = redemption.coupon
                redemption.delete()
                coupon.used_count = max(0, coupon.used_count - 1)
                coupon.save(update_fields=['used_count'])
        except Exception:
            pass

    @property
    def booking_type(self):
        try:
            return self.content_type.app_label
        except Exception:
            return ''

    def get_invoice(self):
        """Return an HTML invoice document string (printable receipt)."""
        booking = self.booking
        if booking is None:
            return '<html><body><p>Booking not found.</p></body></html>'
        provider = None
        for f in ('driver', 'barber', 'carpenter', 'electrician', 'lawyer', 'labourer'):
            if hasattr(booking, f) and getattr(booking, f) is not None:
                provider = getattr(booking, f)
                break
        # Escape every user/DB-sourced value before it is interpolated into HTML.
        cname = escape(booking.consumer.get_full_name() or booking.consumer.username)
        pname = escape((provider.get_full_name() or provider.username) if provider else '—')
        caption = escape(self.content_type.app_label.title() + ' Booking')
        ct_name = escape(self.content_type.name)
        address = escape(booking.address or '')
        city = escape(booking.city or '')
        status_label = escape(booking.get_status_display())
        invoice_number = escape(self.invoice_number)
        gateway = escape(self.gateway or '')
        transaction_ref = escape(self.gateway_payment_id or self.gateway_order_id or '—')
        rows = f"""
          <tr><td>Consumer</td><td>{cname}</td></tr>
          <tr><td>Provider</td><td>{pname}</td></tr>
          <tr><td>{ct_name}</td><td>#{booking.pk}</td></tr>
          <tr><td>Scheduled</td><td>{booking.scheduled_at:%d %b %Y %H:%M}</td></tr>
          <tr><td>Address</td><td>{address}, {city}</td></tr>
          <tr><td>Status</td><td>{status_label}</td></tr>
        """
        discount_rows = ''
        if self.coupon_discount:
            discount_rows += f'\n          <tr><td>Coupon discount</td><td>−₹{self.coupon_discount}</td></tr>'
        if self.wallet_used:
            discount_rows += f'\n          <tr><td>Wallet used</td><td>−₹{self.wallet_used}</td></tr>'
        return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Invoice {invoice_number}</title>
        <style>
          body {{ font-family: Arial, sans-serif; max-width: 640px; margin: 40px auto; color: #222; }}
          h1 {{ color: #F59E0B; }}
          table {{ width: 100%; border-collapse: collapse; margin-top: 16px; }}
          td, th {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
          .total {{ font-weight: bold; background: #FFF7E6; }}
          .muted {{ color: #777; font-size: 12px; margin-top: 16px; }}
        </style></head><body>
        <h1>ALL SERVICES</h1>
        <h2>Invoice {invoice_number}</h2>
        <p class="muted">{caption} · Generated {timezone.now():%d %b %Y %H:%M}</p>
        <table>{rows}
          <tr><td>Subtotal</td><td>₹{self.amount}</td></tr>{discount_rows}
          <tr class="total"><td>Paid</td><td>₹{self.gateway_amount}</td></tr>
          <tr><td>Platform fee ({settings.PLATFORM_FEE_PERCENT}%)</td><td>₹{self.platform_fee}</td></tr>
          <tr><td>Provider payout</td><td>₹{self.provider_payout}</td></tr>
          <tr><td>Payment method</td><td>{self.get_method_display()}</td></tr>
          <tr><td>Gateway</td><td>{gateway}</td></tr>
        </table>
        <p class="muted">Transaction {transaction_ref} · Thank you for using All Services.</p>
        </body></html>"""


class PlatformSettings:
    """Readonly view of platform economics pulled from settings (stored in env)."""
    @staticmethod
    def fee_percent():
        return float(settings.PLATFORM_FEE_PERCENT)

    @staticmethod
    def split(amount):
        from decimal import ROUND_HALF_UP, Decimal
        fee = (amount * Decimal(str(settings.PLATFORM_FEE_PERCENT)) / 100)
        fee = fee.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        return fee, (amount - fee).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)