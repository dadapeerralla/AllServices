from django.urls import path

from .views import (
    PaymentCaptureView, PaymentDetailView, PaymentInitiateView,
    PaymentInvoiceView, PaymentListView, PaymentRefundView,
    RazorpayWebhookView,
)

urlpatterns = [
    path('',                        PaymentListView.as_view(),     name='payment-list'),
    path('initiate/',               PaymentInitiateView.as_view(), name='payment-initiate'),
    path('<int:pk>/',               PaymentDetailView.as_view(),   name='payment-detail'),
    path('<int:pk>/capture/',       PaymentCaptureView.as_view(),  name='payment-capture'),
    path('<int:pk>/refund/',        PaymentRefundView.as_view(),   name='payment-refund'),
    path('<int:pk>/invoice/',       PaymentInvoiceView.as_view(),  name='payment-invoice'),
    path('webhook/razorpay/',       RazorpayWebhookView.as_view(), name='razorpay-webhook'),
]