from decimal import Decimal

from django.conf import settings
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Wallet, evaluate_coupon
from .serializers import CouponValidateSerializer, TopUpSerializer, WalletTransactionSerializer


class WalletView(APIView):
    """The authenticated user's wallet balance and transaction ledger."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Wallet balance + transactions')},
                   summary='My wallet')
    def get(self, request):
        wallet = Wallet.get_for(request.user)
        txns = wallet.transactions.all()[:50]
        return Response({
            'balance': float(wallet.balance),
            'transactions': WalletTransactionSerializer(txns, many=True).data,
        })


@extend_schema(request=TopUpSerializer, responses={200: OpenApiResponse(description='New balance')},
               summary='Top up wallet (demo)')
class WalletTopUpView(APIView):
    """Demo top-up. In production this would be funded by a gateway payment."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not getattr(settings, 'ALLOW_DEMO_TOPUP', False):
            return Response({'detail': 'Wallet top-up is disabled.'},
                            status=status.HTTP_403_FORBIDDEN)
        ser = TopUpSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        wallet = Wallet.get_for(request.user)
        wallet.credit(ser.validated_data['amount'], reason='Top-up')
        return Response({'balance': float(wallet.balance)})


@extend_schema(request=CouponValidateSerializer,
               responses={200: OpenApiResponse(description='Coupon evaluation')},
               summary='Validate a coupon against an amount')
class CouponValidateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = CouponValidateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        amount = ser.validated_data['amount']
        discount, coupon, error = evaluate_coupon(ser.validated_data['code'], amount, request.user)
        if error:
            return Response({'valid': False, 'discount': 0, 'message': error},
                            status=status.HTTP_200_OK)
        return Response({
            'valid': True,
            'code': coupon.code,
            'discount': float(discount),
            'final_amount': float(amount - discount),
            'message': f'{coupon.description or coupon.code} applied.',
        })
