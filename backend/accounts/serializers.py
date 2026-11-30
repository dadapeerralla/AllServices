from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import VerificationRequest

User = get_user_model()

# Maps service_type → (app_label, ModelName)
PROFILE_MAP = {
    'driver':      ('drivers',      'DriverProfile'),
    'barber':      ('barbers',      'BarberProfile'),
    'carpenter':   ('carpenters',   'CarpenterProfile'),
    'electrician': ('electricians', 'ElectricianProfile'),
    'lawyer':      ('lawyers',      'LawyerProfile'),
    'labourer':    ('labourers',    'LabourerProfile'),
}


def serialize_profile(user):
    profile, Ser = get_provider_profile_serializer(user)
    if profile is None:
        return None
    return Ser(profile).data


def get_provider_profile_serializer(user):
    """Return (profile_instance, SerializerClass) for a provider, else (None, None)."""
    if user.user_type != 'provider' or not user.service_type:
        return None, None
    entry = PROFILE_MAP.get(user.service_type)
    if not entry:
        return None, None
    from django.apps import apps
    import importlib
    app_label, model_name = entry
    try:
        model = apps.get_model(app_label, model_name)
        profile = model.objects.filter(user=user).first()
        if not profile:
            return None, None
        module = importlib.import_module(f'{app_label}.serializers')
        Ser = getattr(module, f'{model_name}Serializer')
        return profile, Ser
    except Exception:
        return None, None


class UserSerializer(serializers.ModelSerializer):
    full_name       = serializers.SerializerMethodField()
    service_profile = serializers.SerializerMethodField()

    class Meta:
        model  = User
        fields = [
            'id', 'username', 'email', 'first_name', 'last_name', 'full_name',
            'user_type', 'service_type', 'phone', 'city', 'is_staff', 'service_profile',
        ]
        read_only_fields = ['id', 'user_type', 'service_type', 'is_staff']

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

    def get_service_profile(self, obj):
        return serialize_profile(obj)


class PublicUserSerializer(UserSerializer):
    """Provider-facing view of a user — omits private contact/PII fields."""
    class Meta(UserSerializer.Meta):
        fields = [f for f in UserSerializer.Meta.fields
                  if f not in ('email', 'phone', 'is_staff')]
        read_only_fields = UserSerializer.Meta.read_only_fields


class RegisterSerializer(serializers.ModelSerializer):
    """
    Handles registration for both consumers and providers.
    Provider-specific fields are sent flat alongside user fields.
    The serializer picks out what's needed based on service_type.
    """
    password = serializers.CharField(write_only=True, min_length=6)

    # Provider profile fields (all optional at serializer level; validated in create())
    hourly_rate      = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, default=0)
    daily_rate       = serializers.DecimalField(max_digits=8, decimal_places=2, required=False, default=0)
    bio              = serializers.CharField(required=False, default='', allow_blank=True)
    years_experience = serializers.IntegerField(required=False, default=0)
    # Driver-specific
    vehicle_type     = serializers.CharField(required=False, allow_blank=True, default='')
    license_number   = serializers.CharField(required=False, allow_blank=True, default='')
    # Barber-specific
    specializations      = serializers.CharField(required=False, allow_blank=True, default='')
    service_radius_km    = serializers.IntegerField(required=False, default=5)
    # Carpenter-specific
    wood_specialization  = serializers.CharField(required=False, allow_blank=True, default='')
    has_own_tools        = serializers.BooleanField(required=False, default=True)
    # Electrician-specific
    available_emergency  = serializers.BooleanField(required=False, default=False)
    # Lawyer-specific
    bar_registration     = serializers.CharField(required=False, allow_blank=True, default='')
    practice_areas       = serializers.CharField(required=False, allow_blank=True, default='')
    languages            = serializers.CharField(required=False, allow_blank=True, default='')
    # Labourer-specific
    skills               = serializers.CharField(required=False, allow_blank=True, default='')

    class Meta:
        model  = User
        fields = [
            'username', 'email', 'password', 'first_name', 'last_name',
            'user_type', 'service_type', 'phone', 'city',
            'hourly_rate', 'daily_rate', 'bio', 'years_experience',
            'vehicle_type', 'license_number',
            'specializations', 'service_radius_km',
            'wood_specialization', 'has_own_tools',
            'available_emergency',
            'bar_registration', 'practice_areas', 'languages',
            'skills',
        ]

    def validate_email(self, value):
        if value and User.objects.filter(email__iexact=value.strip()).exists():
            raise serializers.ValidationError('An account with this email already exists.')
        return value.strip().lower() if value else value

    def validate(self, data):
        if data.get('user_type') == 'provider' and not data.get('service_type'):
            raise serializers.ValidationError({'service_type': 'Please select your service type.'})
        return data

    def create(self, validated_data):
        from django.db import transaction
        with transaction.atomic():
            return self._create_atomic(validated_data)

    def _create_atomic(self, validated_data):
        # Pop all profile fields out of user data
        profile_fields = [
            'hourly_rate', 'daily_rate', 'bio', 'years_experience',
            'vehicle_type', 'license_number',
            'specializations', 'service_radius_km',
            'wood_specialization', 'has_own_tools',
            'available_emergency',
            'bar_registration', 'practice_areas', 'languages',
            'skills',
        ]
        profile_data = {f: validated_data.pop(f, None) for f in profile_fields}

        user = User.objects.create_user(**validated_data)

        if user.user_type == 'provider' and user.service_type:
            self._create_profile(user, profile_data)

        return user

    def _create_profile(self, user, data):
        from django.apps import apps
        entry = PROFILE_MAP.get(user.service_type)
        if not entry:
            return
        app_label, model_name = entry

        # Build kwargs relevant to this service
        common = {
            'user': user,
            'hourly_rate': data.get('hourly_rate') or 0,
            'bio': data.get('bio') or '',
            'years_experience': data.get('years_experience') or 0,
        }

        extra = {}
        st = user.service_type
        if st == 'driver':
            extra = {'vehicle_type': data.get('vehicle_type') or 'sedan',
                     'license_number': data.get('license_number') or ''}
        elif st == 'barber':
            extra = {'specializations': data.get('specializations') or '',
                     'service_radius_km': data.get('service_radius_km') or 5}
        elif st == 'carpenter':
            extra = {'wood_specialization': data.get('wood_specialization') or '',
                     'has_own_tools': data.get('has_own_tools') if data.get('has_own_tools') is not None else True}
        elif st == 'electrician':
            extra = {'license_number': data.get('license_number') or '',
                     'available_emergency': data.get('available_emergency') or False}
        elif st == 'lawyer':
            extra = {'bar_registration': data.get('bar_registration') or '',
                     'practice_areas': data.get('practice_areas') or '',
                     'languages': data.get('languages') or ''}
            common['hourly_rate'] = data.get('hourly_rate') or 0
        elif st == 'labourer':
            extra = {'skills': data.get('skills') or '',
                     'daily_rate': data.get('daily_rate') or 0}
            common.pop('hourly_rate')

        ProfileModel = apps.get_model(app_label, model_name)
        ProfileModel.objects.create(**common, **extra)

class VerificationRequestSerializer(serializers.ModelSerializer):
    service = serializers.SerializerMethodField()
    is_verified = serializers.SerializerMethodField()

    class Meta:
        model  = VerificationRequest
        fields = ['id', 'service', 'document_details', 'status', 'admin_comment',
                  'submitted_at', 'reviewed_at', 'is_verified']
        read_only_fields = ['status', 'admin_comment', 'submitted_at', 'reviewed_at']

    def get_service(self, obj):
        return obj.provider.get_service_type_display() if obj.provider.service_type else ''

    def get_is_verified(self, obj):
        return obj.provider.service_profile_is_verified()

    def validate(self, data):
        user = self.context['request'].user
        if user.user_type != 'provider':
            raise serializers.ValidationError('Only providers can request verification.')
        if VerificationRequest.objects.filter(provider=user, status='pending').exists():
            raise serializers.ValidationError('You already have a pending verification request.')
        return data

    def create(self, validated_data):
        validated_data['provider'] = self.context['request'].user
        return super().create(validated_data)


class PasswordChangeSerializer(serializers.Serializer):
    """Authenticated password change."""
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate_old_password(self, value):
        user = self.context['request'].user
        if not user.check_password(value):
            raise serializers.ValidationError('Current password is incorrect.')
        return value

    def save(self, **kwargs):
        user = self.context['request'].user
        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])
        return user


class PasswordResetRequestSerializer(serializers.Serializer):
    """Anonymous — email a reset link. Never reveals whether the email exists."""
    email = serializers.EmailField()

    def save(self, **kwargs):
        from django.conf import settings
        from django.contrib.auth.tokens import default_token_generator
        from django.core.mail import send_mail
        from django.utils.encoding import force_bytes
        from django.utils.http import urlsafe_base64_encode

        user = User.objects.filter(email__iexact=self.validated_data['email']).first()
        if user:
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            link = f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}"
            send_mail(
                '[All Services] Reset your password',
                f'Use this link to reset your password:\n\n{link}\n\n'
                'If you did not request this, you can ignore this email.',
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=True,
            )
        return True


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Anonymous — consume the emailed uid/token and set a new password."""
    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=6)

    def validate(self, data):
        from django.contrib.auth.tokens import default_token_generator
        from django.utils.encoding import force_str
        from django.utils.http import urlsafe_base64_decode

        try:
            pk = force_str(urlsafe_base64_decode(data['uid']))
            user = User.objects.get(pk=pk)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            raise serializers.ValidationError({'uid': 'Invalid reset link.'})
        if not default_token_generator.check_token(user, data['token']):
            raise serializers.ValidationError({'token': 'This reset link is invalid or has expired.'})
        data['user'] = user
        return data

    def save(self, **kwargs):
        user = self.validated_data['user']
        user.set_password(self.validated_data['new_password'])
        user.save(update_fields=['password'])
        return user
