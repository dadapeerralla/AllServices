from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import LabourBooking, LabourerProfile

User = get_user_model()


class LabourBookingStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.labourer_user = User.objects.create_user(
            'lab', password='secret123', user_type='provider', service_type='labourer')
        LabourerProfile.objects.create(user=self.labourer_user, daily_rate=700)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.labourer_client = APIClient()
        self.labourer_client.force_authenticate(self.labourer_user)
        self.booking = LabourBooking.objects.create(
            consumer=self.consumer, labourer=self.labourer_user,
            address='Dockyard', city='Mumbai',
            scheduled_at=timezone.now() + timedelta(days=1),
            work_type='loading', num_workers=2,
            work_days=1, total_amount=1400)

    def _patch(self, client, status_value):
        return client.patch(f'/api/labourers/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.labourer_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.labourer_client, 'completed')
        self.assertEqual(r.status_code, 400)

    def test_provider_only_sees_own_bookings(self):
        other = User.objects.create_user('lab2', password='secret123',
                                         user_type='provider', service_type='labourer')
        LabourerProfile.objects.create(user=other, daily_rate=600)
        r = self.labourer_client.get('/api/labourers/bookings/')
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)


class LabourBookingComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.labourer_user = User.objects.create_user(
            'lab3', password='secret123', user_type='provider', service_type='labourer')
        LabourerProfile.objects.create(user=self.labourer_user, daily_rate=700)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_multiplies_rate_workers_and_days(self):
        r = self.client.post('/api/labourers/bookings/', {
            'labourer': self.labourer_user.pk, 'work_type': 'construction',
            'num_workers': 3, 'work_days': 2,
            'address': 'Site A', 'city': 'Pune',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 4200.0)


class LabourReviewTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust3', password='secret123', user_type='consumer')
        self.labourer_user = User.objects.create_user(
            'lab4', password='secret123', user_type='provider', service_type='labourer')
        LabourerProfile.objects.create(user=self.labourer_user, daily_rate=700)
        self.booking = LabourBooking.objects.create(
            consumer=self.consumer, labourer=self.labourer_user,
            address='Dockyard', city='Mumbai',
            scheduled_at=timezone.now() + timedelta(days=1),
            work_type='loading', num_workers=2,
            work_days=1, total_amount=1400, status='completed')
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _review(self, rating=5):
        return self.client.post('/api/labourers/reviews/', {
            'booking': self.booking.pk, 'rating': rating, 'comment': 'Hard workers',
        }, format='json')

    def test_review_updates_provider_rating(self):
        r = self._review(4)
        self.assertEqual(r.status_code, 201)
        profile = LabourerProfile.objects.get(user=self.labourer_user)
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
