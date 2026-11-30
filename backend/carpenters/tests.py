from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import CarpenterBooking, CarpenterProfile

User = get_user_model()


class CarpenterBookingStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.carpenter_user = User.objects.create_user(
            'carp', password='secret123', user_type='provider', service_type='carpenter')
        CarpenterProfile.objects.create(user=self.carpenter_user, hourly_rate=350)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.carpenter_client = APIClient()
        self.carpenter_client.force_authenticate(self.carpenter_user)
        self.booking = CarpenterBooking.objects.create(
            consumer=self.consumer, carpenter=self.carpenter_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            work_type='repair', materials_by='consumer',
            estimated_duration_hrs=2, total_amount=700)

    def _patch(self, client, status_value):
        return client.patch(f'/api/carpenters/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.carpenter_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.carpenter_client, 'completed')
        self.assertEqual(r.status_code, 400)

    def test_provider_only_sees_own_bookings(self):
        other = User.objects.create_user('carp2', password='secret123',
                                         user_type='provider', service_type='carpenter')
        CarpenterProfile.objects.create(user=other, hourly_rate=200)
        r = self.carpenter_client.get('/api/carpenters/bookings/')
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)


class CarpenterBookingComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.carpenter_user = User.objects.create_user(
            'carp3', password='secret123', user_type='provider', service_type='carpenter')
        CarpenterProfile.objects.create(user=self.carpenter_user, hourly_rate=350)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_uses_provider_rate(self):
        r = self.client.post('/api/carpenters/bookings/', {
            'carpenter': self.carpenter_user.pk, 'work_type': 'installation',
            'materials_by': 'carpenter', 'estimated_duration_hrs': 4,
            'address': 'Kothrud', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 1400.0)


class CarpenterReviewTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust3', password='secret123', user_type='consumer')
        self.carpenter_user = User.objects.create_user(
            'carp4', password='secret123', user_type='provider', service_type='carpenter')
        CarpenterProfile.objects.create(user=self.carpenter_user, hourly_rate=350)
        self.booking = CarpenterBooking.objects.create(
            consumer=self.consumer, carpenter=self.carpenter_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            work_type='repair', materials_by='consumer',
            estimated_duration_hrs=2, total_amount=700, status='completed')
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _review(self, rating=5):
        return self.client.post('/api/carpenters/reviews/', {
            'booking': self.booking.pk, 'rating': rating, 'comment': 'Neat work',
        }, format='json')

    def test_review_updates_provider_rating(self):
        r = self._review(5)
        self.assertEqual(r.status_code, 201)
        profile = CarpenterProfile.objects.get(user=self.carpenter_user)
        self.assertEqual(float(profile.avg_rating), 5.0)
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
