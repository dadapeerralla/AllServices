"""In-app messaging between consumers and providers.

A Conversation is a 1:1 thread between exactly one consumer and one provider.
Messages are ordered chronologically and tracked read/unread per participant.
"""
from django.conf import settings
from django.db import models


class Conversation(models.Model):
    consumer   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversations_as_consumer',
    )
    provider   = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='conversations_as_provider',
    )
    last_message_at = models.DateTimeField(null=True, blank=True)
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-last_message_at', '-created_at']
        constraints = [
            models.UniqueConstraint(fields=['consumer', 'provider'], name='unique_conversation_pair'),
            models.CheckConstraint(condition=~models.Q(consumer=models.F('provider')),
                                   name='conversation_distinct_participants'),
        ]

    def __str__(self):
        return f'Conversation #{self.pk}: {self.consumer} ↔ {self.provider}'

    def other_party(self, user):
        return self.provider if user.pk == self.consumer_id else self.consumer

    def is_participant(self, user):
        return user.pk in (self.consumer_id, self.provider_id)

    def unread_for(self, user):
        return self.messages.filter(is_read=False).exclude(sender=user).count()


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='messages')
    sender       = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='sent_messages')
    body         = models.TextField()
    is_read      = models.BooleanField(default=False)
    created_at   = models.DateTimeField(auto_now_add=True)
    read_at      = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
            models.Index(fields=['is_read']),
        ]

    def __str__(self):
        return f'{self.sender.username}: {self.body[:40]}'

    def mark_read(self):
        if not self.is_read:
            from django.utils import timezone
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])
