"""Shared query helpers for the payments ledger.

The Payment model links to any of the 6 booking types through a GenericForeignKey,
which cannot be filtered directly in SQL. These helpers resolve the provider side
of a booking in Python so callers (payouts, analytics) share one implementation.
"""
from decimal import Decimal

PROVIDER_FIELDS = ('driver', 'barber', 'carpenter', 'electrician', 'lawyer', 'labourer')


def booking_provider(booking):
    """Return the provider User for a booking, or None."""
    if booking is None:
        return None
    for f in PROVIDER_FIELDS:
        if hasattr(booking, f):
            value = getattr(booking, f)
            if value is not None:
                return value
    return None


def provider_payments(provider, status='paid'):
    """Payments (of the given status) owed to ``provider``."""
    from .models import Payment
    qs = Payment.objects.filter(provider=provider)
    if status:
        qs = qs.filter(status=status)
    return qs


def provider_earnings(provider):
    """Total payout owed to a provider from paid (non-refunded) payments."""
    from django.db.models import Sum
    total = provider_payments(provider, status='paid').aggregate(s=Sum('provider_payout'))['s']
    return total or Decimal('0')
