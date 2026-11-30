from django.urls import path
from .views import (
    RegisterView, ProfileView, ProviderListView, ProviderDetailView,
    VerificationRequestView, ProviderProfileView, LogoutView,
    PasswordChangeView, PasswordResetRequestView, PasswordResetConfirmView,
)

urlpatterns = [
    path('register/',           RegisterView.as_view(),        name='register'),
    path('profile/',            ProfileView.as_view(),         name='profile'),
    path('provider-profile/',   ProviderProfileView.as_view(), name='provider-profile'),
    path('logout/',             LogoutView.as_view(),          name='logout'),
    path('password/change/',    PasswordChangeView.as_view(),  name='password-change'),
    path('password/reset/',     PasswordResetRequestView.as_view(), name='password-reset'),
    path('password/reset/confirm/', PasswordResetConfirmView.as_view(), name='password-reset-confirm'),
    path('providers/',          ProviderListView.as_view(),    name='provider-list'),
    path('providers/<int:pk>/', ProviderDetailView.as_view(),  name='provider-detail'),
    path('verification/',       VerificationRequestView.as_view(), name='verification-request'),
]
