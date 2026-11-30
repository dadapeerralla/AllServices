from django.contrib.auth import get_user_model
from rest_framework import serializers

from analytics.services import SERVICE_BY_KEY

from .models import Favorite

User = get_user_model()


class FavoriteSerializer(serializers.ModelSerializer):
    provider_details = serializers.SerializerMethodField()

    class Meta:
        model  = Favorite
        fields = ['id', 'service', 'provider', 'provider_details', 'created_at']
        read_only_fields = ['id', 'provider_details', 'created_at']

    def get_provider_details(self, obj):
        user = obj.provider
        profile = user.profile_object()
        details = {
            'id': user.pk,
            'name': user.get_full_name() or user.username,
            'city': user.city,
            'is_available': getattr(profile, 'is_available', False),
            'is_verified': getattr(profile, 'is_verified', False),
            'avg_rating': float(getattr(profile, 'avg_rating', 0) or 0),
            'total_reviews': getattr(profile, 'total_reviews', 0),
            'hourly_rate': float(getattr(profile, 'hourly_rate', 0) or 0),
            'daily_rate': float(getattr(profile, 'daily_rate', 0) or 0),
            'profile_id': getattr(profile, 'pk', None),
        }
        meta = SERVICE_BY_KEY.get(obj.service, {})
        details['service_label'] = meta.get('label', obj.service)
        details['service_icon'] = meta.get('icon', '🔧')
        return details

    def validate(self, data):
        user = self.context['request'].user
        if user.user_type != 'consumer':
            raise serializers.ValidationError('Only consumers can save providers.')
        provider = data.get('provider')
        if provider is None or provider.user_type != 'provider':
            raise serializers.ValidationError({'provider': 'Not a valid provider.'})
        if data.get('service') not in SERVICE_BY_KEY:
            raise serializers.ValidationError({'service': 'Unknown service.'})
        if Favorite.objects.filter(consumer=user, provider=provider).exists():
            raise serializers.ValidationError({'provider': 'Already saved.'})
        return data

    def create(self, validated_data):
        validated_data['consumer'] = self.context['request'].user
        return super().create(validated_data)
