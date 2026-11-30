from django.urls import path

from .views import (
    PayoutAccountView, PayoutSummaryView,
    WithdrawalDecisionView, WithdrawalDetailView, WithdrawalListCreateView,
)

urlpatterns = [
    path('summary/',            PayoutSummaryView.as_view(),        name='payout-summary'),
    path('account/',            PayoutAccountView.as_view(),        name='payout-account'),
    path('withdrawals/',        WithdrawalListCreateView.as_view(), name='withdrawal-list'),
    path('withdrawals/<int:pk>/', WithdrawalDetailView.as_view(),   name='withdrawal-detail'),
    path('withdrawals/<int:pk>/decide/', WithdrawalDecisionView.as_view(), name='withdrawal-decide'),
]
