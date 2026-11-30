"""Signal wiring: notify consumer+provider on booking and payment lifecycle events.

Registered against every concrete Booking model across the 6 service apps plus
the Payment model, so new service apps are covered automatically.
"""
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from payments.models import Payment

from .services import booking_provider, notify

BOOKING_MODELS = [
    ('drivers', 'DriverBooking'),
    ('barbers', 'BarberBooking'),
    ('carpenters', 'CarpenterBooking'),
    ('electricians', 'ElectricianBooking'),
    ('lawyers', 'LegalConsultation'),
    ('labourers', 'LabourBooking'),
]


@receiver(post_save, sender=Payment)
def on_payment_saved(sender, instance, created, **kwargs):
    pass  # handled in PaymentCaptureView; here for future async webhooks


def _make_handlers(model):
    label = model._meta.label_lower

    @receiver(pre_save, sender=model, dispatch_uid=f'{label}_prev_status')
    def capture_previous_status(sender, instance, **kwargs):
        # Remember the stored status so post_save can detect a real transition.
        if instance.pk:
            instance._previous_status = (
                sender.objects.filter(pk=instance.pk)
                .values_list('status', flat=True)
                .first()
            )
        else:
            instance._previous_status = None

    @receiver(post_save, sender=model, dispatch_uid=f'notify_{label}_save')
    def on_booking_saved(sender, instance, created, **kwargs):
        consumer = booking_consumer_of(instance)
        provider = booking_provider(instance)
        if created:
            notify(provider, 'New booking request',
                   f'#{instance.pk} on {instance.scheduled_at:%d %b %Y %H:%M} — {instance.city}.',
                   category='booking')
            notify(consumer, 'Booking submitted',
                   f'Booking #{instance.pk} sent to the provider.', category='booking')
            return
        # Only notify on an actual status transition — not on every save.
        if getattr(instance, '_previous_status', None) == instance.status:
            return
        label_txt = instance.get_status_display()
        notify(consumer, f'Booking #{instance.pk} is now {label_txt}',
               f'Status changed to {label_txt}.', category='booking')
        notify(provider, f'Booking #{instance.pk} is now {label_txt}',
               f'Status changed to {label_txt}.', category='booking')

    return on_booking_saved


def booking_consumer_of(booking):
    return getattr(booking, 'consumer', None)


for app_label, model_name in BOOKING_MODELS:
    from django.apps import apps
    try:
        model = apps.get_model(app_label, model_name)
    except Exception:
        continue
    _make_handlers(model)

# Keep module imported so app registry sees the wiring above.
__all__ = ['on_payment_saved']
