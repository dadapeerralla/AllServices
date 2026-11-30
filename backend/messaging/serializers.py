from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Conversation, Message

User = get_user_model()


def _name(user):
    if user is None:
        return '—'
    return user.get_full_name() or user.username


class MessageSerializer(serializers.ModelSerializer):
    sender_name  = serializers.SerializerMethodField()
    is_mine      = serializers.SerializerMethodField()

    class Meta:
        model  = Message
        fields = ['id', 'conversation', 'sender', 'sender_name', 'body', 'is_read', 'is_mine', 'created_at', 'read_at']
        read_only_fields = ['id', 'conversation', 'sender', 'sender_name', 'is_read', 'is_mine', 'created_at', 'read_at']

    def get_sender_name(self, obj):
        return _name(obj.sender)

    def get_is_mine(self, obj):
        request = self.context.get('request')
        return bool(request and request.user.pk == obj.sender_id)


class ConversationSerializer(serializers.ModelSerializer):
    other_party   = serializers.SerializerMethodField()
    other_party_id = serializers.SerializerMethodField()
    last_message  = serializers.SerializerMethodField()
    unread_count  = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()

    class Meta:
        model  = Conversation
        fields = ['id', 'consumer', 'provider', 'other_party', 'other_party_id',
                  'last_message', 'last_message_at', 'unread_count', 'message_count', 'created_at']
        read_only_fields = fields

    def _user(self):
        return self.context['request'].user

    def get_other_party(self, obj):
        return _name(obj.other_party(self._user()))

    def get_other_party_id(self, obj):
        return obj.other_party(self._user()).pk

    def get_last_message(self, obj):
        msg = obj.messages.order_by('-created_at').first()
        if msg is None:
            return None
        return {'id': msg.pk, 'body': msg.body, 'sender_id': msg.sender_id,
                'sender_name': _name(msg.sender), 'created_at': msg.created_at}

    def get_unread_count(self, obj):
        return obj.unread_for(self._user())

    def get_message_count(self, obj):
        return obj.messages.count()


class ConversationStartSerializer(serializers.Serializer):
    """Find or create the 1:1 conversation with another user."""
    recipient_id = serializers.IntegerField()
    message      = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_recipient_id(self, value):
        user = self.context['request'].user
        if value == user.pk:
            raise serializers.ValidationError('You cannot start a conversation with yourself.')
        try:
            recipient = User.objects.get(pk=value)
        except User.DoesNotExist:
            raise serializers.ValidationError('Recipient not found.')
        self.recipient = recipient
        return value

    def save(self, **kwargs):
        user = self.context['request'].user
        recipient = self.recipient
        consumer = user if user.user_type == 'consumer' else recipient
        provider = recipient if user.user_type == 'consumer' else user

        if user.user_type == recipient.user_type == 'provider':
            raise serializers.ValidationError({'recipient_id': 'Two providers cannot message each other.'})
        if user.user_type == recipient.user_type == 'consumer':
            raise serializers.ValidationError({'recipient_id': 'Two consumers cannot message each other.'})

        conversation, _ = Conversation.objects.get_or_create(consumer=consumer, provider=provider)
        body = (self.validated_data.get('message') or '').strip()
        if body:
            Message.objects.create(conversation=conversation, sender=user, body=body)
            from django.utils import timezone
            conversation.last_message_at = timezone.now()
            conversation.save(update_fields=['last_message_at', 'updated_at'])
            _notify(recipient, user, body)
        return conversation


def _notify(recipient, sender, body):
    from notifications.services import notify
    notify(recipient, f'New message from {_name(sender)}', body[:140], category='message', email=False)
