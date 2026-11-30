from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from drivers.models import DriverProfile

User = get_user_model()


class AuthFlowTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_consumer_registration(self):
        r = self.client.post('/api/auth/register/', {
            'username': 'consumer1', 'password': 'secret123',
            'first_name': 'A', 'last_name': 'User',
            'user_type': 'consumer', 'city': 'Pune',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['user_type'], 'consumer')
        u = User.objects.get(username='consumer1')
        self.assertEqual(u.user_type, 'consumer')

    def test_provider_registration_creates_profile(self):
        r = self.client.post('/api/auth/register/', {
            'username': 'driver1', 'password': 'secret123',
            'first_name': 'D', 'last_name': 'R',
            'user_type': 'provider', 'service_type': 'driver',
            'vehicle_type': 'sedan', 'hourly_rate': '250', 'city': 'Mumbai',
        }, format='json')
        self.assertEqual(r.status_code, 201)
        u = User.objects.get(username='driver1')
        profile = u.profile_object()
        self.assertIsNotNone(profile)
        self.assertEqual(float(profile.hourly_rate), 250.0)
        self.assertFalse(profile.is_verified)

    def test_login_returns_tokens(self):
        User.objects.create_user('tester', password='secret123')
        r = self.client.post('/api/auth/token/', {
            'username': 'tester', 'password': 'secret123'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.data)
        self.assertIn('refresh', r.data)


class VerificationFlowTests(TestCase):
    def setUp(self):
        self.provider = User.objects.create_user(
            'driver_v', password='secret123',
            user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.provider, hourly_rate=100)
        self.consumer = User.objects.create_user('cust', password='secret123')
        self.pc = APIClient()
        self.pc.force_authenticate(self.provider)
        self.cc = APIClient()
        self.cc.force_authenticate(self.consumer)

    def test_provider_submit_verification(self):
        r = self.pc.post('/api/auth/verification/', {
            'document_details': 'DL-98765'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['status'], 'pending')

    def test_duplicate_pending_request_rejected(self):
        from accounts.models import VerificationRequest
        VerificationRequest.objects.create(provider=self.provider)
        r = self.pc.post('/api/auth/verification/', {
            'document_details': 'DL-999'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_consumer_cannot_request_verification(self):
        r = self.cc.post('/api/auth/verification/', {
            'document_details': 'x'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_admin_approval_flips_profile_verified(self):
        from accounts.models import VerificationRequest
        vr = VerificationRequest.objects.create(provider=self.provider)
        from accounts.admin import flip_verified
        flip_verified(VerificationRequest.objects.filter(pk=vr.pk), 'approved')
        vr.refresh_from_db()
        self.assertEqual(vr.status, 'approved')
        self.assertTrue(self.provider.profile_object().is_verified)