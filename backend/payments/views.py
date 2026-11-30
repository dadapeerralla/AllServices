import json
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from notifications.services import notify

from .gateways import GatewayError, get_gateway
from .models import Payment
from .serializers import PaymentInitiateSerializer, PaymentSerializer
from .services import booking_provider, provider_payments


def _can_view_payment(user, payment):
    """Consumers see their own payments; providers see payments for their bookings."""
    if user.is_staff or payment.consumer_id == user.pk:
        return True
    if payment.provider_id is not None:
        return payment.provider_id == user.pk
    provider = booking_provider(payment.booking)
    return provider is not None and provider.pk == user.pk


@extend_schema(request=PaymentInitiateSerializer,
               responses={201: OpenApiResponse(description='Payment created with gateway order')},
               summary='Initiate payment for a booking')
class PaymentInitiateView(APIView):
    """Consumer initiates payment for a booking. Returns gateway order + checkout hints."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = PaymentInitiateSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        with transaction.atomic():
            result = ser.create_order()
        payment_id = result['payment']['id']
        notify(
            request.user,
            f'Payment initiated — {result["payment"]["invoice_number"]}',
            f'Order ₹{result["payment"]["amount"]} created via {result["payment"]["gateway"]}.',
            category='payment',
        )
        return Response(result, status=status.HTTP_201_CREATED)


class PaymentListView(generics.ListAPIView):
    """List the authenticated user's payments (consumer sees what they paid; provider sees payouts)."""
    serializer_class   = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related('consumer', 'provider', 'content_type')
        if user.is_staff:
            return qs
        if user.user_type == 'consumer':
            return qs.filter(consumer=user)
        return qs.filter(provider=user, status='paid')


class PaymentDetailView(generics.RetrieveAPIView):
    serializer_class   = PaymentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        qs = Payment.objects.select_related('consumer', 'provider', 'content_type')
        if user.is_staff:
            return qs
        if user.user_type == 'consumer':
            return qs.filter(consumer=user)
        return provider_payments(user, status=None).select_related('consumer', 'provider', 'content_type')


@extend_schema(responses={200: PaymentSerializer}, summary='Capture/verify a pending payment')
class PaymentCaptureView(APIView):
    """
    Mock mode:  consumer POSTs capture to instantly mark paid.
    Razorpay:   the capture endpoint accepts the client-side capture payload
                (razorpay_order_id / razorpay_payment_id / razorpay_signature)
                and verifies the signature server-side.
    """
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk, consumer=request.user, status='pending')
        gateway = get_gateway()
        try:
            if payment.gateway == 'razorpay':
                gateway_payment_id = gateway.verify_payment(payment, request.data)
            else:
                gateway_payment_id = payment.gateway_order_id
            payment.mark_paid(method=request.data.get('method') or payment.method,
                              gateway_payment_id=gateway_payment_id,
                              notes='Captured via gateway webhook flow.')
        except GatewayError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        booking = payment.booking
        booking_ref = f' Booking #{booking.pk} is being processed.' if booking is not None else ''
        notify(request.user, f'Payment successful — {payment.invoice_number}',
               f'₹{payment.amount} paid.{booking_ref}',
               category='payment')
        if booking is not None:
            provider = booking_provider(booking)
            if provider is not None:
                notify(provider, f'Payment received — {payment.invoice_number}',
                       f'Consumer paid ₹{payment.amount}. Provider payout ₹{payment.provider_payout}.',
                       category='payment')
        return Response(PaymentSerializer(payment).data)


@extend_schema(responses={200: PaymentSerializer}, summary='Refund a paid payment')
class PaymentRefundView(APIView):
    """Refund a paid payment (owner or staff). Processed through the gateway."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        payment = get_object_or_404(Payment, pk=pk)
        is_owner = payment.consumer_id == request.user.pk
        if not (is_owner or request.user.is_staff):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)
        if payment.status != 'paid':
            return Response({'detail': 'Only paid payments can be refunded.'}, status=400)

        window_days = getattr(settings, 'REFUND_WINDOW_DAYS', 7)
        if window_days and not request.user.is_staff and payment.paid_at:
            if timezone.now() - payment.paid_at > timedelta(days=window_days):
                return Response(
                    {'detail': 'The refund window has expired; please contact support.'},
                    status=status.HTTP_400_BAD_REQUEST)

        if payment.gateway == 'razorpay':
            try:
                get_gateway().refund(payment)
            except GatewayError as e:
                return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        payment.refund(notes=request.data.get('notes', ''))
        notify(payment.consumer, f'Refund issued — {payment.invoice_number}',
               f'₹{payment.amount} refunded to your account.', category='payment')
        return Response(PaymentSerializer(payment).data)


@extend_schema(responses={200: OpenApiResponse(description='HTML invoice string')},
               summary='Printable invoice for a payment')
class PaymentInvoiceView(APIView):
    """Printable HTML invoice — visible to the owner, its provider, or staff."""
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        payment = get_object_or_404(
            Payment.objects.select_related('consumer', 'content_type'), pk=pk)
        if not _can_view_payment(request.user, payment):
            return Response({'detail': 'Not allowed.'}, status=status.HTTP_403_FORBIDDEN)
        return Response({'invoice_number': payment.invoice_number,
                         'html': payment.get_invoice()})


@extend_schema(exclude=True, request=None, responses={200: OpenApiResponse(description='Ack')})
class RazorpayWebhookView(APIView):
    """Entrypoint for server-to-server webhooks (order.paid etc.).

    Razorpay signs the *raw* request body and sends the digest in the
    ``X-Razorpay-Signature`` header. We verify against the raw bytes, then
    process the event inside a row-locked transaction so duplicate deliveries
    cannot double-process a payment.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        raw_body = request.body
        signature = request.headers.get('X-Razorpay-Signature', '')
        try:
            get_gateway().verify_webhook(raw_body, signature)
        except GatewayError as e:
            return Response({'detail': str(e)}, status=status.HTTP_400_BAD_REQUEST)

        try:
            payload = json.loads(raw_body or b'{}')
            order_id = payload['payload']['order']['entity']['id']
        except (ValueError, KeyError, TypeError):
            return Response({'status': 'ignored'})

        with transaction.atomic():
            payment = (Payment.objects.select_for_update()
                       .filter(gateway_order_id=order_id).first())
            if payment is None:
                return Response({'status': 'ignored'})
            if payment.status != 'paid':
                payment_id = (payload.get('payload', {})
                              .get('payment', {})
                              .get('entity', {})
                              .get('id'))
                payment.mark_paid(gateway_payment_id=payment_id,
                                  notes='Webhook (order.paid).')
                booking = payment.booking
                if booking is not None:
                    notify(booking.consumer, f'Payment successful — {payment.invoice_number}',
                           f'₹{payment.amount} paid.', category='payment')
                    provider = booking_provider(booking)
                    if provider is not None:
                        notify(provider, f'Payment received — {payment.invoice_number}',
                               f'₹{payment.amount} paid.', category='payment')
        return Response({'status': 'ok'})