from rest_framework import serializers

from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model  = Notification
        fields = ['id', 'title', 'message', 'category', 'is_read', 'created_at']
        read_only_fields = fields

    def update(self, instance, validated_data):
        if 'is_read' in validated_data:
            instance.is_read = validated_data['is_read']
            instance.save(update_fields=['is_read'])
        return instance