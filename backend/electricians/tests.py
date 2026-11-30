from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import ElectricianBooking, ElectricianProfile

User = get_user_model()


class ElectricianBookingStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.electrician_user = User.objects.create_user(
            'elec', password='secret123', user_type='provider', service_type='electrician')
        ElectricianProfile.objects.create(user=self.electrician_user, hourly_rate=400)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.electrician_client = APIClient()
        self.electrician_client.force_authenticate(self.electrician_user)
        self.booking = ElectricianBooking.objects.create(
            consumer=self.consumer, electrician=self.electrician_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            priority='urgent', work_type='repair',
            estimated_duration_hrs=2, total_amount=800)

    def _patch(self, client, status_value):
        return client.patch(f'/api/electricians/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.electrician_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.electrician_client, 'completed')
        self.assertEqual(r.status_code, 400)

    def test_provider_only_sees_own_bookings(self):
        other = User.objects.create_user('elec2', password='secret123',
                                         user_type='provider', service_type='electrician')
        ElectricianProfile.objects.create(user=other, hourly_rate=300)
        r = self.electrician_client.get('/api/electricians/bookings/')
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)


class ElectricianBookingComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.electrician_user = User.objects.create_user(
            'elec3', password='secret123', user_type='provider', service_type='electrician')
        ElectricianProfile.objects.create(user=self.electrician_user, hourly_rate=400)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_uses_provider_rate(self):
        r = self.client.post('/api/electricians/bookings/', {
            'electrician': self.electrician_user.pk, 'priority': 'emergency',
            'work_type': 'wiring', 'estimated_duration_hrs': 3,
            'address': 'Kothrud', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 1200.0)


class ElectricianReviewTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust3', password='secret123', user_type='consumer')
        self.electrician_user = User.objects.create_user(
            'elec4', password='secret123', user_type='provider', service_type='electrician')
        ElectricianProfile.objects.create(user=self.electrician_user, hourly_rate=400)
        self.booking = ElectricianBooking.objects.create(
            consumer=self.consumer, electrician=self.electrician_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            priority='normal', work_type='repair',
            estimated_duration_hrs=2, total_amount=800, status='completed')
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _review(self, rating=5):
        return self.client.post('/api/electricians/reviews/', {
            'booking': self.booking.pk, 'rating': rating, 'comment': 'Fixed fast',
        }, format='json')

    def test_review_updates_provider_rating(self):
        r = self._review(3)
        self.assertEqual(r.status_code, 201)
        profile = ElectricianProfile.objects.get(user=self.electrician_user)
        self.assertEqual(float(profile.avg_rating), 3.0)
        self.assertEqual(profile.total_reviews, 1)

    def test_cannot_review_incomplete_booking(self):
        self.booking.status = 'pending'
        self.booking.save()
        r = self._review()
        self.assertEqual(r.status_code, 400)

    def test_cannot_review_twice(self):
        self._review()
        r = self._review()
        self.assertEqual(r.status_code, 400)
