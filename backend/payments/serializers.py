from rest_framework import serializers

from .models import BOOKING_MODEL_MAP, PAYMENT_METHODS, Payment, PlatformSettings, resolve_booking


class PaymentSerializer(serializers.ModelSerializer):
    booking_type  = serializers.SerializerMethodField()
    booking_id    = serializers.SerializerMethodField()
    consumer_name = serializers.SerializerMethodField()
    provider_name = serializers.SerializerMethodField()
    gateway_amount = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = ['id', 'invoice_number', 'consumer', 'consumer_name', 'booking_type',
                  'booking_id', 'provider_name', 'amount', 'platform_fee', 'provider_payout',
                  'coupon_discount', 'wallet_used', 'gateway_amount',
                  'status', 'method', 'gateway', 'gateway_order_id', 'gateway_payment_id',
                  'notes', 'created_at', 'paid_at']
        read_only_fields = fields

    def get_gateway_amount(self, obj):
        return float(obj.gateway_amount)

    def get_booking_type(self, obj):
        return obj.content_type.app_label

    def get_booking_id(self, obj):
        return obj.object_id

    def get_consumer_name(self, obj):
        return obj.consumer.get_full_name() or obj.consumer.username

    def get_provider_name(self, obj):
        provider = obj.provider
        if provider is None:
            from .services import booking_provider
            provider = booking_provider(obj.booking)
        if provider is None:
            return None
        return provider.get_full_name() or provider.username


class PaymentInitiateSerializer(serializers.Serializer):
    booking_type = serializers.ChoiceField(choices=list(BOOKING_MODEL_MAP.keys()))
    booking_id   = serializers.IntegerField()
    method       = serializers.ChoiceField(choices=PAYMENT_METHODS, default='upi')
    coupon_code  = serializers.CharField(required=False, allow_blank=True, default='')
    use_wallet   = serializers.BooleanField(required=False, default=False)

    def validate_booking_id(self, value):
        return value

    def validate(self, data):
        user = self.context['request'].user
        booking = resolve_booking(data['booking_type'], data['booking_id'])
        if booking is None:
            raise serializers.ValidationError({'booking_id': 'Booking not found.'})
        if booking.consumer != user:
            raise serializers.ValidationError({'booking_id': 'You can only pay for your own bookings.'})
        data['booking'] = booking
        return data

    def create_order(self):
        from decimal import Decimal

        from wallet.models import CouponRedemption, InsufficientFunds, evaluate_coupon
        from wallet.models import Wallet, get_wallet_balance

        from .gateways import get_gateway

        data = self.validated_data
        user = self.context['request'].user
        booking = data['booking']
        method = data.get('method', 'upi')

        existing = Payment.objects.filter(
            content_type_id=payment_content_type(booking), object_id=booking.pk,
        ).exclude(status='failed').exists()
        if existing:
            raise serializers.ValidationError({'booking_id': 'This booking already has a payment pending or paid.'})

        gross = booking.total_amount
        discount, coupon, coupon_error = evaluate_coupon(data.get('coupon_code', ''), gross, user)
        if coupon_error:
            raise serializers.ValidationError({'coupon_code': coupon_error})

        after_discount = gross - discount
        wallet_used = Decimal('0.00')
        if data.get('use_wallet'):
            wallet_used = min(get_wallet_balance(user), after_discount)
            if wallet_used < Decimal('0.00'):
                wallet_used = Decimal('0.00')

        fee, payout = PlatformSettings.split(gross)
        payment = Payment.objects.create(
            consumer=user,
            content_type=payment_content_type(booking),
            object_id=booking.pk,
            amount=gross,
            platform_fee=fee,
            provider_payout=payout,
            coupon_discount=discount,
            wallet_used=wallet_used,
            method=method,
        )

        # Debit the wallet and record the coupon redemption for this payment.
        if wallet_used > 0:
            try:
                Wallet.get_for(user).debit(
                    wallet_used, reason='Booking payment', reference=payment.invoice_number)
            except InsufficientFunds as e:
                raise serializers.ValidationError({'use_wallet': str(e)}) from e
        if coupon is not None and discount > 0:
            CouponRedemption.objects.create(coupon=coupon, user=user, payment=payment, amount_off=discount)
            coupon.used_count += 1
            coupon.save(update_fields=['used_count'])

        # Nothing left to charge through a gateway — settle immediately.
        if payment.gateway_amount <= 0:
            payment.gateway = 'wallet' if wallet_used > 0 else payment.gateway
            payment.mark_paid(method='wallet', notes='Settled from wallet/coupon.')
            return {'payment': PaymentSerializer(payment).data, 'order': {'mode': 'settled'},
                    'checkout': {'instant': True}}

        try:
            order = get_gateway().create_order(payment)
        except Exception as e:
            payment.status = 'failed'
            payment.notes = str(e)[:300]
            payment.save(update_fields=['status', 'notes', 'updated_at'])
            raise serializers.ValidationError({'detail': f'Gateway error: {e}'}) from e
        payment.save(update_fields=['gateway', 'gateway_order_id', 'status', 'updated_at'])
        result = {'payment': PaymentSerializer(payment).data, 'order': order}
        if payment.gateway == 'mock':
            result['checkout'] = {'instant': True}
        else:
            result['checkout'] = {
                'key': order.get('key', ''),
                'order_id': order.get('order_id', ''),
                'amount': order.get('amount', 0),
                'currency': order.get('currency', 'INR'),
            }
        return result


def payment_content_type(booking):
    from django.contrib.contenttypes.models import ContentType
    return ContentType.objects.get_for_model(booking)