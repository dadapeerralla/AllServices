from decimal import Decimal

from rest_framework import serializers

from .models import PayoutAccount, WithdrawalRequest, balance_for


class PayoutAccountSerializer(serializers.ModelSerializer):
    summary = serializers.SerializerMethodField()

    class Meta:
        model  = PayoutAccount
        fields = ['id', 'method', 'upi_id', 'account_holder', 'account_number',
                  'ifsc_code', 'is_verified', 'summary', 'updated_at']
        read_only_fields = ['id', 'is_verified', 'summary', 'updated_at']

    def get_summary(self, obj):
        return obj.summary()

    def validate(self, data):
        method = data.get('method', getattr(self.instance, 'method', 'upi'))
        if method == 'upi':
            if not data.get('upi_id') and not getattr(self.instance, 'upi_id', ''):
                raise serializers.ValidationError({'upi_id': 'UPI ID is required for UPI payouts.'})
        else:
            for field in ('account_holder', 'account_number', 'ifsc_code'):
                if not data.get(field) and not getattr(self.instance, field, ''):
                    raise serializers.ValidationError({field: 'This field is required for bank payouts.'})
        return data


class WithdrawalSerializer(serializers.ModelSerializer):
    provider_name = serializers.SerializerMethodField()

    class Meta:
        model  = WithdrawalRequest
        fields = ['id', 'provider', 'provider_name', 'amount', 'status', 'reference',
                  'admin_comment', 'requested_at', 'processed_at']
        read_only_fields = ['id', 'provider', 'provider_name', 'status', 'reference',
                            'admin_comment', 'requested_at', 'processed_at']

    def get_provider_name(self, obj):
        return obj.provider.get_full_name() or obj.provider.username

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError('Amount must be greater than zero.')
        return value

    def validate(self, data):
        user = self.context['request'].user
        if user.user_type != 'provider':
            raise serializers.ValidationError('Only providers can request payouts.')
        if not hasattr(user, 'payout_account'):
            raise serializers.ValidationError('Add a payout account before requesting a withdrawal.')
        balance = balance_for(user)
        available = balance['available_balance']
        if data['amount'] > available:
            raise serializers.ValidationError(
                {'amount': f'Amount exceeds available balance of ₹{available}.'}
            )
        return data

    def create(self, validated_data):
        user = self.context['request'].user
        withdrawal = WithdrawalRequest.objects.create(provider=user, **validated_data)
        from notifications.services import notify
        notify(user, 'Withdrawal requested',
               f'Your withdrawal of ₹{withdrawal.amount} is being processed.',
               category='payout')
        return withdrawal


class WithdrawalDecisionSerializer(serializers.Serializer):
    """Staff decision on a pending withdrawal."""
    action  = serializers.ChoiceField(choices=['approve', 'reject', 'mark_paid'])
    reference = serializers.CharField(required=False, allow_blank=True, default='')
    comment   = serializers.CharField(required=False, allow_blank=True, default='')
