from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from drivers.models import DriverProfile, DriverBooking
from .models import Notification
from .services import notify

User = get_user_model()


class NotificationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.provider = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.provider, hourly_rate=200)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_booking_creation_fires_notifications(self):
        self.client.post('/api/drivers/bookings/', {
            'driver': self.provider.pk, 'trip_type': 'hourly',
            'duration_hours': 2, 'vehicle_by': 'consumer',
            'address': 'Aundh', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertTrue(Notification.objects.filter(recipient=self.provider,
                                                    category='booking').exists())
        self.assertTrue(Notification.objects.filter(recipient=self.consumer,
                                                    category='booking').exists())

    def test_notify_creates_record(self):
        n = notify(self.consumer, 'Hello', 'World', category='system')
        self.assertEqual(Notification.objects.filter(pk=n.pk).count(), 1)

    def test_mark_all_read(self):
        notify(self.consumer, 'A', category='system')
        notify(self.consumer, 'B', category='system')
        r = self.client.post('/api/notifications/mark-all-read/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Notification.objects.filter(recipient=self.consumer, is_read=False).count(), 0)

    def test_unread_count(self):
        notify(self.consumer, 'A', category='system')
        r = self.client.get('/api/notifications/unread-count/')
        self.assertEqual(r.data['unread'], 1)