"""Payment gateway abstraction.

Two gateway modes (settings.GATEWAY_MODE):
  * mock     — instant success, used for development/demo and CI tests.
  * razorpay — real order creation + signature verification over HTTPS.

Both expose the same interface so the rest of the platform never talks to a
specific provider directly.
"""
import base64
import hashlib
import hmac
import json
import urllib.error
import urllib.request
from urllib.parse import urlencode

from django.conf import settings


class GatewayError(Exception):
    pass


class BaseGateway:
    mode = 'base'

    def create_order(self, payment):
        """Return dict with at least id/fake order id to hand to the client."""
        raise NotImplementedError

    def verify_payment(self, payment, payload):
        """Server-side verification that a payment actually succeeded."""
        raise NotImplementedError

    def verify_webhook(self, raw_body, signature):
        """Verify a server-to-server webhook against the raw request body."""
        raise NotImplementedError

    def refund(self, payment, amount=None):
        """Refund a captured payment. Returns a gateway acknowledgement dict."""
        raise NotImplementedError


class MockGateway(BaseGateway):
    mode = 'mock'

    def create_order(self, payment):
        payment.gateway = 'mock'
        payment.gateway_order_id = f'mock-{str(payment.invoice_number)}'
        return {'order_id': payment.gateway_order_id, 'amount': float(payment.gateway_amount), 'mode': 'mock'}

    def verify_payment(self, payment, payload):
        return True

    def verify_webhook(self, raw_body, signature):
        return True

    def refund(self, payment, amount=None):
        return {'id': f'mock-refund-{payment.invoice_number}', 'status': 'processed', 'mode': 'mock'}


class RazorpayGateway(BaseGateway):
    mode = 'razorpay'
    BASE = 'https://api.razorpay.com'

    def _auth_header(self):
        token = f'{settings.RAZORPAY_KEY_ID}:{settings.RAZORPAY_KEY_SECRET}'
        return {'Authorization': 'Basic ' + base64.b64encode(token.encode()).decode(),
                'Content-Type': 'application/json'}

    def _post(self, path, data):
        req = urllib.request.Request(
            self.BASE + path, data=json.dumps(data).encode(),
            headers=self._auth_header(), method='POST')
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise GatewayError(f'Razorpay {e.code}: {e.read().decode()[:300]}') from e

    def _get(self, path):
        req = urllib.request.Request(self.BASE + path, headers=self._auth_header())
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as e:
            raise GatewayError(f'Razorpay {e.code}: {e.read().decode()[:300]}') from e

    def create_order(self, payment):
        data = self._post('/v1/orders', {
            'amount': int(payment.gateway_amount * 100),
            'currency': 'INR',
            'receipt': payment.invoice_number,
            'notes': {'payment_pk': payment.pk},
        })
        payment.gateway = 'razorpay'
        payment.gateway_order_id = data['id']
        return {'order_id': data['id'], 'amount': int(payment.gateway_amount * 100),
                'currency': 'INR', 'key': settings.RAZORPAY_KEY_ID, 'mode': 'razorpay'}

    def verify_payment(self, payment, payload):
        """Verify a Razorpay webhook (order.paid) or client-side capture payload."""
        rzp_signature = payload.get('razorpay_signature', '')
        # Webhook payloads verify against the event body.
        if 'payload' in payload and 'payment' in payload.get('payload', {}):
            entity = payload['payload']['payment']['entity']
            expected = entity.get('id', '')
            data = payload['event'] + '|' + expected
        else:
            order_id = payload.get('razorpay_order_id', '')
            payment_id = payload.get('razorpay_payment_id', '')
            data = order_id + '|' + payment_id
            expected = payment_id
        secret = settings.RAZORPAY_KEY_SECRET
        mac = hmac.new(secret.encode(), data.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, rzp_signature):
            raise GatewayError('Signature mismatch')
        return expected

    def verify_webhook(self, raw_body, signature):
        """Verify a Razorpay webhook: HMAC-SHA256 of the raw body, keyed by secret."""
        secret = settings.RAZORPAY_KEY_SECRET
        if not secret:
            raise GatewayError('Razorpay secret not configured.')
        if not signature:
            raise GatewayError('Missing X-Razorpay-Signature header.')
        if isinstance(raw_body, str):
            raw_body = raw_body.encode()
        mac = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(mac, signature):
            raise GatewayError('Webhook signature mismatch.')
        return True

    def refund(self, payment, amount=None):
        """Refund a captured Razorpay payment (full or partial)."""
        if not payment.gateway_payment_id:
            raise GatewayError('No gateway payment id on record for this payment.')
        refund_amount = amount if amount is not None else payment.amount
        return self._post(
            f'/v1/payments/{payment.gateway_payment_id}/refund',
            {'amount': int(refund_amount * 100), 'speed': 'normal'},
        )


def get_gateway():
    if settings.GATEWAY_MODE == 'razorpay':
        if not (settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET):
            raise GatewayError('Razorpay keys not configured — set GATEWAY_MODE=mock or add keys.')
        return RazorpayGateway()
    return MockGateway()