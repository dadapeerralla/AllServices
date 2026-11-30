from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from drivers.models import DriverProfile, DriverBooking
from payments.models import Payment

from .models import Coupon, CouponRedemption, Wallet, WalletTransaction, evaluate_coupon

User = get_user_model()


class WalletTests(TestCase):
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
        self.client = APIClient()
        self.client.force_authenticate(self.consumer)

    def _initiate(self, **extra):
        payload = {'booking_type': 'drivers', 'booking_id': self.booking.pk, 'method': 'upi'}
        payload.update(extra)
        return self.client.post('/api/payments/initiate/', payload, format='json')

    def test_topup_credits_wallet(self):
        r = self.client.post('/api/wallet/topup/', {'amount': '1000'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['balance'], 1000.0)
        self.assertEqual(WalletTransaction.objects.filter(kind='credit').count(), 1)

    def test_partial_wallet_payment(self):
        self.client.post('/api/wallet/topup/', {'amount': '100'}, format='json')
        r = self._initiate(use_wallet=True)
        self.assertEqual(r.status_code, 201)
        p = r.data['payment']
        self.assertEqual(float(p['wallet_used']), 100.0)
        self.assertEqual(float(p['gateway_amount']), 500.0)
        self.assertEqual(p['status'], 'pending')
        self.assertEqual(float(Wallet.get_for(self.consumer).balance), 0.0)

    def test_full_wallet_settles_immediately(self):
        self.client.post('/api/wallet/topup/', {'amount': '1000'}, format='json')
        r = self._initiate(use_wallet=True)
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data['payment']['status'], 'paid')
        self.assertEqual(r.data['order']['mode'], 'settled')
        self.assertEqual(float(Wallet.get_for(self.consumer).balance), 400.0)

    def test_percent_coupon_applied(self):
        Coupon.objects.create(code='SAVE10', discount_type='percent', value=10)
        r = self._initiate(coupon_code='save10')
        self.assertEqual(r.status_code, 201)
        p = r.data['payment']
        self.assertEqual(float(p['coupon_discount']), 60.0)
        self.assertEqual(float(p['gateway_amount']), 540.0)
        self.assertTrue(CouponRedemption.objects.filter(user=self.consumer).exists())
        self.assertEqual(Coupon.objects.get(code='SAVE10').used_count, 1)

    def test_unknown_coupon_rejected(self):
        r = self._initiate(coupon_code='NOPE')
        self.assertEqual(r.status_code, 400)

    def test_coupon_below_min_amount_rejected(self):
        Coupon.objects.create(code='BIG', discount_type='flat', value=100, min_amount=1000)
        discount, coupon, error = evaluate_coupon('BIG', Decimal('600'), self.consumer)
        self.assertEqual(discount, Decimal('0.00'))
        self.assertIn('at least', error)

    def test_coupon_per_user_limit(self):
        Coupon.objects.create(code='ONCE', discount_type='flat', value=50, per_user_limit=1)
        CouponRedemption.objects.create(coupon=Coupon.objects.get(code='ONCE'), user=self.consumer, amount_off=50)
        discount, coupon, error = evaluate_coupon('ONCE', Decimal('600'), self.consumer)
        self.assertEqual(discount, Decimal('0.00'))
        self.assertIn('already used', error)

    def test_refund_recredits_wallet_and_releases_coupon(self):
        self.client.post('/api/wallet/topup/', {'amount': '100'}, format='json')
        Coupon.objects.create(code='SAVE10', discount_type='percent', value=10, per_user_limit=1)
        r = self._initiate(use_wallet=True, coupon_code='SAVE10')
        pid = r.data['payment']['id']
        # Wallet 100 used; coupon 60 off; gateway 440 (mock).
        self.client.post(f'/api/payments/{pid}/capture/', {}, format='json')
        self.assertEqual(Payment.objects.get(pk=pid).status, 'paid')
        self.assertEqual(float(Wallet.get_for(self.consumer).balance), 0.0)

        self.client.post(f'/api/payments/{pid}/refund/', {}, format='json')
        self.assertEqual(Payment.objects.get(pk=pid).status, 'refunded')
        self.assertEqual(float(Wallet.get_for(self.consumer).balance), 100.0)
        self.assertEqual(Coupon.objects.get(code='SAVE10').used_count, 0)

    def test_coupon_validate_endpoint(self):
        Coupon.objects.create(code='SAVE10', discount_type='percent', value=10)
        r = self.client.post('/api/wallet/coupons/validate/', {'code': 'SAVE10', 'amount': '600'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.data['valid'])
        self.assertEqual(r.data['discount'], 60.0)
