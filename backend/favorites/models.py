"""Consumers can save (bookmark) providers they like for quick rebooking."""
from django.conf import settings
from django.db import models


class Favorite(models.Model):
    consumer   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorites')
    provider   = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='favorited_by')
    service    = models.CharField(max_length=20, help_text='Service key, e.g. drivers')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['consumer', 'provider'], name='unique_favorite_provider'),
        ]
        indexes = [models.Index(fields=['consumer', 'service'])]

    def __str__(self):
        return f'{self.consumer.username} ★ {self.provider.username} ({self.service})'
