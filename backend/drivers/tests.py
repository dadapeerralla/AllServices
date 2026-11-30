from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import DriverProfile, DriverBooking

User = get_user_model()


class DriverBookingStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.driver_user = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver')
        driver = DriverProfile.objects.create(user=self.driver_user, hourly_rate=200)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.driver_client = APIClient()
        self.driver_client.force_authenticate(self.driver_user)
        self.booking = DriverBooking.objects.create(
            consumer=self.consumer, driver=self.driver_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            trip_type='hourly', duration_hours=2, total_amount=400)

    def _patch(self, client, status_value):
        return client.patch(f'/api/drivers/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.driver_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.driver_client, 'completed')  # pending -> completed directly
        self.assertEqual(r.status_code, 400)

    def test_cannot_change_completed_booking(self):
        self.booking.status = 'completed'
        self.booking.save()
        r = self._patch(self.driver_client, 'confirmed')
        self.assertEqual(r.status_code, 400)


class DriverBookingComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.driver_user = User.objects.create_user(
            'drv2', password='secret123', user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.driver_user, hourly_rate=150)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_uses_provider_rate(self):
        r = self.client.post('/api/drivers/bookings/', {
            'driver': self.driver_user.pk, 'trip_type': 'hourly',
            'duration_hours': 3, 'vehicle_by': 'consumer',
            'address': 'Kothrud', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 450.0)