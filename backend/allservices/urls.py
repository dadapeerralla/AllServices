from django.contrib import admin
from django.urls import path, include
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView, SpectacularRedocView

from accounts.views import (
    CookieTokenObtainPairView, CookieTokenRefreshView, HealthView,
)

urlpatterns = [
    path('admin/', admin.site.urls),
    # Health probe
    path('api/health/', HealthView.as_view(), name='health'),
    # API documentation (OpenAPI 3 + Swagger/ReDoc UIs)
    path('api/schema/',                 SpectacularAPIView.as_view(),     name='schema'),
    path('api/schema/swagger-ui/',      SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/schema/redoc/',           SpectacularRedocView.as_view(url_name='schema'),  name='redoc'),
    # Auth
    path('api/auth/token/',         CookieTokenObtainPairView.as_view(),  name='token_obtain'),
    path('api/auth/token/refresh/', CookieTokenRefreshView.as_view(),     name='token_refresh'),
    path('api/auth/',               include('accounts.urls')),
    # Service apps — each mounted at its own /api/{service}/ namespace
    path('api/drivers/',      include('drivers.urls')),
    path('api/barbers/',      include('barbers.urls')),
    path('api/carpenters/',   include('carpenters.urls')),
    path('api/electricians/', include('electricians.urls')),
    path('api/lawyers/',      include('lawyers.urls')),
    path('api/labourers/',    include('labourers.urls')),
    # Commercial platform services
    path('api/payments/',       include('payments.urls')),
    path('api/notifications/',  include('notifications.urls')),
    path('api/messaging/',      include('messaging.urls')),
    path('api/payouts/',        include('payouts.urls')),
    path('api/analytics/',      include('analytics.urls')),
    path('api/favorites/',      include('favorites.urls')),
    path('api/wallet/',         include('wallet.urls')),
]