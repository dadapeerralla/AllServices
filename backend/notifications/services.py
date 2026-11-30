"""Notification + email dispatch helpers used by the platform services."""
import logging

from django.core.mail import send_mail
from django.conf import settings

logger = logging.getLogger(__name__)


def notify(recipient, title, message='', category='system', email=True):
    """Create an in-app notification; also notify by email when the user set one.

    Pass ``email=False`` for high-frequency events (e.g. chat messages) where an
    email per event would be noisy.
    """
    if recipient is None:
        return None
    from .models import Notification
    n = Notification.objects.create(recipient=recipient, title=title, message=message, category=category)
    if email and recipient.email:
        try:
            send_mail(
                f'[All Services] {title}',
                message or title,
                settings.DEFAULT_FROM_EMAIL,
                [recipient.email],
                fail_silently=True,
            )
        except Exception:
            logger.exception('Email dispatch failed for %s', recipient.email)
    return n


def booking_consumer(booking):
    return getattr(booking, 'consumer', None)


def booking_provider(booking):
    for f in ('driver', 'barber', 'carpenter', 'electrician', 'lawyer', 'labourer'):
        if hasattr(booking, f) and getattr(booking, f) is not None:
            return getattr(booking, f)
    return None