from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import LegalConsultation, LawyerProfile

User = get_user_model()


class LegalConsultationStateMachineTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.lawyer_user = User.objects.create_user(
            'law', password='secret123', user_type='provider', service_type='lawyer')
        LawyerProfile.objects.create(user=self.lawyer_user, hourly_rate=600)
        self.consumer_client = APIClient()
        self.consumer_client.force_authenticate(self.consumer)
        self.lawyer_client = APIClient()
        self.lawyer_client.force_authenticate(self.lawyer_user)
        self.booking = LegalConsultation.objects.create(
            consumer=self.consumer, lawyer=self.lawyer_user,
            address='High Court', city='Chennai',
            scheduled_at=timezone.now() + timedelta(days=1),
            legal_area='property', consultation_type='initial',
            duration_minutes=60, total_amount=600)

    def _patch(self, client, status_value):
        return client.patch(f'/api/lawyers/bookings/{self.booking.pk}/',
                            {'status': status_value}, format='json')

    def test_consumer_can_cancel_pending(self):
        r = self._patch(self.consumer_client, 'cancelled')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'cancelled')

    def test_provider_can_confirm_then_start_then_complete(self):
        for s in ('confirmed', 'in_progress', 'completed'):
            r = self._patch(self.lawyer_client, s)
            self.assertEqual(r.status_code, 200, f'step {s} failed: {r.data}')
        self.booking.refresh_from_db()
        self.assertEqual(self.booking.status, 'completed')

    def test_consumer_cannot_confirm(self):
        r = self._patch(self.consumer_client, 'confirmed')
        self.assertEqual(r.status_code, 400)

    def test_cannot_skip_states(self):
        r = self._patch(self.lawyer_client, 'completed')
        self.assertEqual(r.status_code, 400)

    def test_provider_only_sees_own_bookings(self):
        other = User.objects.create_user('law2', password='secret123',
                                         user_type='provider', service_type='lawyer')
        LawyerProfile.objects.create(user=other, hourly_rate=500)
        r = self.lawyer_client.get('/api/lawyers/bookings/')
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)


class LegalConsultationComputationTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust2', password='secret123')
        self.lawyer_user = User.objects.create_user(
            'law3', password='secret123', user_type='provider', service_type='lawyer')
        LawyerProfile.objects.create(user=self.lawyer_user, hourly_rate=600)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def test_total_amount_prorates_hourly_rate_by_minutes(self):
        r = self.client.post('/api/lawyers/bookings/', {
            'lawyer': self.lawyer_user.pk, 'legal_area': 'business',
            'consultation_type': 'contract_review', 'duration_minutes': 90,
            'address': 'MG Road', 'city': 'Bangalore',
            'scheduled_at': '2026-12-01T10:00:00Z',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(float(r.data['total_amount']), 900.0)


class LegalReviewTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust3', password='secret123', user_type='consumer')
        self.lawyer_user = User.objects.create_user(
            'law4', password='secret123', user_type='provider', service_type='lawyer')
        LawyerProfile.objects.create(user=self.lawyer_user, hourly_rate=600)
        self.booking = LegalConsultation.objects.create(
            consumer=self.consumer, lawyer=self.lawyer_user,
            address='High Court', city='Chennai',
            scheduled_at=timezone.now() + timedelta(days=1),
            legal_area='property', consultation_type='initial',
            duration_minutes=60, total_amount=600, status='completed')
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _review(self, rating=5):
        return self.client.post('/api/lawyers/reviews/', {
            'booking': self.booking.pk, 'rating': rating, 'comment': 'Clear advice',
        }, format='json')

    def test_review_updates_provider_rating(self):
        r = self._review(5)
        self.assertEqual(r.status_code, 201)
        profile = LawyerProfile.objects.get(user=self.lawyer_user)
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
