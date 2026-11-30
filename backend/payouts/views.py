from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import PayoutAccount, WithdrawalRequest, balance_for
from .serializers import (
    PayoutAccountSerializer, WithdrawalDecisionSerializer, WithdrawalSerializer,
)


class PayoutSummaryView(APIView):
    """Derived balance ledger for the authenticated provider."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Provider balance summary')},
                   summary='Provider earnings & available balance')
    def get(self, request):
        balance = balance_for(request.user)
        account = PayoutAccount.objects.filter(provider=request.user).first()
        return Response({
            **{k: float(v) for k, v in balance.items()},
            'has_payout_account': account is not None,
            'payout_account': PayoutAccountSerializer(account).data if account else None,
        })


class PayoutAccountView(APIView):
    """View / create / update the provider's payout destination."""
    permission_classes = [IsAuthenticated]

    def get_object(self, request):
        return PayoutAccount.objects.filter(provider=request.user).first()

    def get(self, request):
        account = self.get_object(request)
        if account is None:
            return Response({'detail': 'No payout account set up.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(PayoutAccountSerializer(account).data)

    def put(self, request):
        return self._save(request)

    def patch(self, request):
        return self._save(request)

    def _save(self, request):
        if request.user.user_type != 'provider':
            return Response({'detail': 'Only providers have payout accounts.'}, status=status.HTTP_403_FORBIDDEN)
        account = self.get_object(request)
        ser = PayoutAccountSerializer(account, data=request.data, partial=account is not None)
        ser.is_valid(raise_exception=True)
        ser.save(provider=request.user) if account is None else ser.save()
        return Response(ser.data, status=status.HTTP_201_CREATED if account is None else status.HTTP_200_OK)


class WithdrawalListCreateView(generics.ListCreateAPIView):
    """Provider lists their withdrawals and requests new ones."""
    serializer_class   = WithdrawalSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = WithdrawalRequest.objects.select_related('provider')
        if self.request.user.is_staff:
            return qs
        return qs.filter(provider=self.request.user)


class WithdrawalDetailView(generics.RetrieveAPIView):
    serializer_class   = WithdrawalSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = WithdrawalRequest.objects.select_related('provider')
        if self.request.user.is_staff:
            return qs
        return qs.filter(provider=self.request.user)


@extend_schema(request=WithdrawalDecisionSerializer,
               responses={200: WithdrawalSerializer}, summary='Approve / reject / mark-paid a withdrawal (staff)')
class WithdrawalDecisionView(APIView):
    """Staff-only transition of a pending withdrawal."""
    permission_classes = [IsAdminUser]

    def post(self, request, pk):
        withdrawal = WithdrawalRequest.objects.filter(pk=pk).first()
        if withdrawal is None:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        ser = WithdrawalDecisionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        action = ser.validated_data['action']
        reference = ser.validated_data.get('reference', '')
        comment = ser.validated_data.get('comment', '')

        transitions = {'approve': 'approved', 'reject': 'rejected', 'mark_paid': 'paid'}
        if withdrawal.status in ('rejected', 'paid'):
            return Response({'detail': f'Withdrawal already {withdrawal.status}.'}, status=status.HTTP_400_BAD_REQUEST)

        withdrawal.set_status(transitions[action], reference=reference, comment=comment)
        from notifications.services import notify
        notify(withdrawal.provider, f'Withdrawal {withdrawal.get_status_display()}',
               f'₹{withdrawal.amount} — {withdrawal.get_status_display()}.', category='payout')
        return Response(WithdrawalSerializer(withdrawal).data)
