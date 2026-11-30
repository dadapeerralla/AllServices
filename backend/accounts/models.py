from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

SERVICE_TYPE_CHOICES = [
    ('driver',      'Driver'),
    ('barber',      'Barber'),
    ('carpenter',   'Carpenter'),
    ('electrician', 'Electrician'),
    ('lawyer',      'Lawyer'),
    ('labourer',    'Daily Labourer'),
]


class User(AbstractUser):
    USER_TYPE_CHOICES = [('consumer', 'Consumer'), ('provider', 'Provider')]

    user_type    = models.CharField(max_length=10, choices=USER_TYPE_CHOICES, default='consumer')
    service_type = models.CharField(max_length=15, choices=SERVICE_TYPE_CHOICES, null=True, blank=True)
    phone        = models.CharField(max_length=15, blank=True)
    city         = models.CharField(max_length=100, blank=True)

    class Meta:
        constraints = [
            # Emails are unique (case-insensitive) when present; blanks may repeat.
            models.UniqueConstraint(
                Lower('email'),
                condition=~Q(email=''),
                name='unique_nonempty_email_ci',
            ),
        ]

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def __str__(self):
        label = self.service_type if self.service_type else self.user_type
        return f"{self.get_full_name() or self.username} ({label})"

    def profile_object(self):
        """Return the service-specific profile object, if any."""
        if self.user_type != 'provider' or not self.service_type:
            return None
        from django.apps import apps
        map_ = {
            'driver': ('drivers', 'DriverProfile'),
            'barber': ('barbers', 'BarberProfile'),
            'carpenter': ('carpenters', 'CarpenterProfile'),
            'electrician': ('electricians', 'ElectricianProfile'),
            'lawyer': ('lawyers', 'LawyerProfile'),
            'labourer': ('labourers', 'LabourerProfile'),
        }
        entry = map_.get(self.service_type)
        if not entry:
            return None
        try:
            return apps.get_model(*entry).objects.filter(user=self).first()
        except Exception:
            return None

    def service_profile_is_verified(self):
        profile = self.profile_object()
        return bool(profile and profile.is_verified)


class VerificationRequest(models.Model):
    """Provider asks to be verified; admin approves/rejects which flips is_verified."""
    STATUS = [('pending', 'Pending'), ('approved', 'Approved'), ('rejected', 'Rejected')]

    provider         = models.OneToOneField(User, on_delete=models.CASCADE, related_name='verification_request')
    document_details = models.TextField(blank=True, help_text='Licence/registration/ID numbers for review')
    status           = models.CharField(max_length=10, choices=STATUS, default='pending')
    admin_comment    = models.TextField(blank=True)
    submitted_at     = models.DateTimeField(auto_now_add=True)
    reviewed_at      = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.provider.username} — {self.get_status_display()}'
