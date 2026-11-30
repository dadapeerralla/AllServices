from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from drivers.models import DriverProfile, DriverBooking
from .models import Payment

User = get_user_model()


class PaymentFlowTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.other = User.objects.create_user('other', password='secret123', user_type='consumer')
        self.provider = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.provider, hourly_rate=200)
        self.booking = DriverBooking.objects.create(
            consumer=self.consumer, driver=self.provider,
            address='FC Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            trip_type='hourly', duration_hours=3, total_amount=600)
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)
        self.other_client = APIClient()
        self.other_client.force_authenticate(self.other)

    def _initiate(self, client):
        return client.post('/api/payments/initiate/', {
            'booking_type': 'drivers', 'booking_id': self.booking.pk,
            'method': 'upi'}, format='json')

    def test_initiate_creates_payment_with_commission_split(self):
        r = self._initiate(self.client)
        self.assertEqual(r.status_code, 201)
        p = r.data['payment']
        self.assertEqual(r.data['order']['mode'], 'mock')
        self.assertEqual(float(p['amount']), 600.00)
        self.assertEqual(float(p['platform_fee']), 60.00)
        self.assertEqual(float(p['provider_payout']), 540.00)
        self.assertEqual(p['status'], 'pending')
        self.assertIn('AS-', p['invoice_number'])

    def test_cannot_pay_for_someone_elses_booking(self):
        r = self._initiate(self.other_client)
        self.assertEqual(r.status_code, 400)

    def test_mock_capture_marks_paid(self):
        created = self._initiate(self.client).data['payment']
        r = self.client.post(f'/api/payments/{created["id"]}/capture/', {}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'paid')
        self.assertIsNotNone(Payment.objects.get(pk=created['id']).paid_at)

    def test_double_payment_prevented(self):
        self._initiate(self.client)
        r = self._initiate(self.client)
        self.assertEqual(r.status_code, 400)

    def test_invoice_renders(self):
        created = self._initiate(self.client).data['payment']
        r = self.client.get(f'/api/payments/{created["id"]}/invoice/')
        self.assertEqual(r.status_code, 200)
        self.assertIn('Invoice', r.data['html'])

    def test_refund_flow(self):
        created = self._initiate(self.client).data['payment']
        self.client.post(f'/api/payments/{created["id"]}/capture/', {}, format='json')
        r = self.client.post(f'/api/payments/{created["id"]}/refund/', {}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'refunded')

    def test_refund_requires_paid(self):
        created = self._initiate(self.client).data['payment']
        r = self.client.post(f'/api/payments/{created["id"]}/refund/', {}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_payment_list_only_own(self):
        self._initiate(self.client)
        r = self.client.get('/api/payments/')
        self.assertEqual(r.status_code, 200)
        rows = r.data['results'] if isinstance(r.data, dict) else r.data
        self.assertEqual(len(rows), 1)