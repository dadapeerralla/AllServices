from rest_framework import serializers

from .models import WalletTransaction


class WalletTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model  = WalletTransaction
        fields = ['id', 'amount', 'kind', 'reason', 'reference', 'created_at']
        read_only_fields = fields


class TopUpSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    MAX = 10000

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError('Amount must be greater than zero.')
        if value > self.MAX:
            raise serializers.ValidationError(f'Demo top-up is capped at ₹{self.MAX}.')
        return value


class CouponValidateSerializer(serializers.Serializer):
    code   = serializers.CharField()
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
