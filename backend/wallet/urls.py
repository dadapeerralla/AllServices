from django.urls import path

from .views import CouponValidateView, WalletTopUpView, WalletView

urlpatterns = [
    path('',                     WalletView.as_view(),         name='wallet'),
    path('topup/',               WalletTopUpView.as_view(),    name='wallet-topup'),
    path('coupons/validate/',    CouponValidateView.as_view(), name='coupon-validate'),
]
