from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import BarberBooking, BarberProfile

User = get_user_model()


class BarberBookingStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.barber_user = User.objects.create_user(
            'bar', password='secret123', user_type='provider', service_type='barber')
        BarberProfile.objects.create(user=self.barber_user, hourly_rate=300)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.barber_client = APIClient()
        self.barber_client.force_authenticate(self.barber_user)
        self.booking = BarberBooking.objects.create(
            consumer=self.consumer, barber=self.barber_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            requested_services='Haircut, Beard Trim', duration_estimate=60, total_amount=300)

    def _patch(self, client, status_value):
        return client.patch(f'/api/barbers/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.barber_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.barber_client, 'completed')
        self.assertEqual(r.status_code, 400)

    def test_provider_only_sees_own_bookings(self):
        other = User.objects.create_user('bar2', password='secret123',
                                         user_type='provider', service_type='barber')
        BarberProfile.objects.create(user=other, hourly_rate=200)
        r = self.barber_client.get('/api/barbers/bookings/')
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)


class BarberBookingComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.barber_user = User.objects.create_user(
            'bar3', password='secret123', user_type='provider', service_type='barber')
        BarberProfile.objects.create(user=self.barber_user, hourly_rate=300)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_prorates_hourly_rate_by_minutes(self):
        r = self.client.post('/api/barbers/bookings/', {
            'barber': self.barber_user.pk, 'requested_services': 'Haircut, Facial',
            'duration_estimate': 90, 'address': 'Kothrud', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 450.0)


class BarberReviewTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust3', password='secret123', user_type='consumer')
        self.barber_user = User.objects.create_user(
            'bar4', password='secret123', user_type='provider', service_type='barber')
        BarberProfile.objects.create(user=self.barber_user, hourly_rate=300)
        self.booking = BarberBooking.objects.create(
            consumer=self.consumer, barber=self.barber_user,
            address='MG Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            requested_services='Haircut', duration_estimate=60,
            total_amount=300, status='completed')
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _review(self, rating=5):
        return self.client.post('/api/barbers/reviews/', {
            'booking': self.booking.pk, 'rating': rating, 'comment': 'Great cut',
        }, format='json')

    def test_review_updates_provider_rating(self):
        r = self._review(4)
        self.assertEqual(r.status_code, 201)
        profile = BarberProfile.objects.get(user=self.barber_user)
        self.assertEqual(float(profile.avg_rating), 4.0)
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
