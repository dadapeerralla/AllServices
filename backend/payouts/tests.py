from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from drivers.models import DriverProfile, DriverBooking
from payments.models import Payment
from payments.services import provider_earnings

from .models import PayoutAccount, WithdrawalRequest, balance_for

User = get_user_model()


class PayoutFlowTests(TestCase):
    def setUp(self):
        self.consumer = User.objects.create_user('cust', password='secret123', user_type='consumer')
        self.provider = User.objects.create_user(
            'drv', password='secret123', user_type='provider', service_type='driver')
        DriverProfile.objects.create(user=self.provider, hourly_rate=200)
        self.booking = DriverBooking.objects.create(
            consumer=self.consumer, driver=self.provider,
            address='FC Road', city='Pune',
            scheduled_at=timezone.now() + timedelta(days=1),
            trip_type='hourly', duration_hours=3, total_amount=600)
        # Simulate a settled payment (₹600 gross, ₹540 payout).
        from django.contrib.contenttypes.models import ContentType
        Payment.objects.create(
            consumer=self.consumer,
            content_type=ContentType.objects.get_for_model(DriverBooking),
            object_id=self.booking.pk,
            amount=Decimal('600.00'), platform_fee=Decimal('60.00'),
            provider_payout=Decimal('540.00'), status='paid', paid_at=timezone.now(),
        )
        self.client = APIClient()
        self.client.force_authenticate(self.provider)

    def test_earnings_and_available_balance(self):
        self.assertEqual(provider_earnings(self.provider), Decimal('540.00'))
        b = balance_for(self.provider)
        self.assertEqual(b['available_balance'], Decimal('540.00'))

    def test_withdrawal_requires_payout_account(self):
        r = self.client.post('/api/payouts/withdrawals/', {'amount': '500'}, format='json')
        self.assertEqual(r.status_code, 400)

    def test_full_withdrawal_flow(self):
        r = self.client.put('/api/payouts/account/', {'method': 'upi', 'upi_id': 'drv@bank'}, format='json')
        self.assertEqual(r.status_code, 201)

        r = self.client.post('/api/payouts/withdrawals/', {'amount': '500'}, format='json')
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['status'], 'pending')
        wid = r.data['id']

        # Pending request reduces available balance.
        summary = self.client.get('/api/payouts/summary/').data
        self.assertEqual(summary['available_balance'], 40.0)
        self.assertEqual(summary['pending_withdrawal'], 500.0)

        # Over-withdraw is rejected.
        r = self.client.post('/api/payouts/withdrawals/', {'amount': '100'}, format='json')
        self.assertEqual(r.status_code, 400)

        # Staff approves then marks paid.
        admin = User.objects.create_superuser('admin', 'a@a.com', 'admin123')
        ac = APIClient()
        ac.force_authenticate(admin)
        self.assertEqual(ac.post(f'/api/payouts/withdrawals/{wid}/decide/', {'action': 'approve'}, format='json').status_code, 200)
        self.assertEqual(ac.post(f'/api/payouts/withdrawals/{wid}/decide/', {'action': 'mark_paid', 'reference': 'UTR123'}, format='json').status_code, 200)

        WithdrawalRequest.objects.get(pk=wid).refresh_from_db()
        self.assertEqual(WithdrawalRequest.objects.get(pk=wid).status, 'paid')
        self.assertEqual(balance_for(self.provider)['total_withdrawn'], Decimal('500.00'))

    def test_non_staff_cannot_decide(self):
        PayoutAccount.objects.create(provider=self.provider, method='upi', upi_id='x@y')
        wid = self.client.post('/api/payouts/withdrawals/', {'amount': '100'}, format='json').data['id']
        r = self.client.post(f'/api/payouts/withdrawals/{wid}/decide/', {'action': 'approve'}, format='json')
        self.assertEqual(r.status_code, 403)

    def test_consumer_cannot_withdraw(self):
        cc = APIClient()
        cc.force_authenticate(self.consumer)
        r = cc.post('/api/payouts/withdrawals/', {'amount': '10'}, format='json')
        self.assertEqual(r.status_code, 400)
