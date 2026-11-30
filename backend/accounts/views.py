from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from .serializers import (
    RegisterSerializer, UserSerializer, PublicUserSerializer, VerificationRequestSerializer,
    get_provider_profile_serializer,
    PasswordChangeSerializer, PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer,
)
from .models import VerificationRequest

User = get_user_model()

# The refresh token is mirrored into an HttpOnly cookie so it never has to be
# stored in JavaScript. The token is still returned in the response body for
# non-browser clients and backwards compatibility.
REFRESH_COOKIE = 'refresh_token'


def _refresh_cookie_path():
    return '/api/auth/'


def set_refresh_cookie(response, token):
    response.set_cookie(
        REFRESH_COOKIE,
        token,
        max_age=int(settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME'].total_seconds()),
        httponly=True,
        # Only require HTTPS when TLS is actually enabled, so plain-HTTP local
        # deployments (e.g. docker-compose) still receive the cookie.
        secure=getattr(settings, 'SECURE_ENABLED', not settings.DEBUG),
        samesite='Lax',
        path=_refresh_cookie_path(),
    )
    return response


def clear_refresh_cookie(response):
    response.delete_cookie(REFRESH_COOKIE, path=_refresh_cookie_path())
    return response


class CookieTokenObtainPairView(TokenObtainPairView):
    """JWT login that also stores the refresh token in an HttpOnly cookie."""

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        refresh = response.data.get('refresh')
        if refresh:
            set_refresh_cookie(response, refresh)
        return response


class CookieTokenRefreshView(APIView):
    """Refresh access tokens from the HttpOnly cookie (or a body token)."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        refresh = request.data.get('refresh') or request.COOKIES.get(REFRESH_COOKIE)
        if not refresh:
            return Response({'detail': 'No refresh token provided.'},
                            status=status.HTTP_400_BAD_REQUEST)
        serializer = TokenRefreshSerializer(data={'refresh': refresh})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as e:
            raise InvalidToken(e.args[0])
        data = serializer.validated_data
        response = Response(data)
        set_refresh_cookie(response, data.get('refresh', refresh))
        return response


class RegisterView(generics.CreateAPIView):
    serializer_class   = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class   = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user


class ProviderListView(generics.ListAPIView):
    """List all providers across all services (optionally filtered by service_type or city)."""
    serializer_class   = PublicUserSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        qs = User.objects.filter(user_type='provider')
        service = self.request.query_params.get('service')
        city    = self.request.query_params.get('city')
        if service:
            qs = qs.filter(service_type=service)
        if city:
            qs = qs.filter(city__icontains=city)
        return qs


class ProviderDetailView(generics.RetrieveAPIView):
    serializer_class   = PublicUserSerializer
    permission_classes = [AllowAny]
    queryset           = User.objects.filter(user_type='provider')


class PasswordChangeView(APIView):
    """Authenticated password change (requires the current password)."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = PasswordChangeSerializer(data=request.data, context={'request': request})
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({'detail': 'Password updated successfully.'})


class LogoutView(APIView):
    """Blacklist the supplied / cookie refresh token and clear the cookie."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        refresh = request.data.get('refresh') or request.COOKIES.get(REFRESH_COOKIE)
        if refresh:
            try:
                RefreshToken(refresh).blacklist()
            except Exception:
                pass
        return clear_refresh_cookie(Response({'detail': 'Logged out.'}))


class PasswordResetRequestView(APIView):
    """Anonymous — trigger an emailed reset link."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        ser = PasswordResetRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({'detail': 'If that email is registered, a reset link has been sent.'})


class PasswordResetConfirmView(APIView):
    """Anonymous — set a new password using the emailed uid/token."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        ser = PasswordResetConfirmSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response({'detail': 'Password reset successful. You can now sign in.'})


class VerificationRequestView(generics.ListCreateAPIView):
    """Providers submit and view their verification request."""
    serializer_class   = VerificationRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return VerificationRequest.objects.filter(provider=self.request.user)


class HealthView(APIView):
    """Liveness/readiness probe: 200 when the app and DB are reachable."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            with connection.cursor() as cur:
                cur.execute('SELECT 1')
        except Exception:
            return Response({'status': 'error', 'database': 'unreachable'},
                            status=status.HTTP_503_SERVICE_UNAVAILABLE)
        return Response({'status': 'ok', 'database': 'ok'})


class ProviderProfileView(APIView):
    """
    Read / update the authenticated provider's service-specific profile.
    Fields available depend on the provider's service type (rate, bio,
    availability, skills, licence numbers, etc.). `is_verified` and ratings
    are read-only; verification is handled through the verification flow.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        profile, Ser = get_provider_profile_serializer(request.user)
        if profile is None:
            return Response({'detail': 'No provider profile found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(Ser(profile).data)

    def patch(self, request):
        profile, Ser = get_provider_profile_serializer(request.user)
        if profile is None:
            return Response({'detail': 'No provider profile found.'}, status=status.HTTP_404_NOT_FOUND)
        ser = Ser(profile, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)
