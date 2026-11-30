"""Reusable, service-agnostic view bases shared by all 6 service apps.

Each service app subclasses these with its own models/serializers, so the
booking state machine, ownership scoping and review endpoints live in one
place instead of being copy-pasted across drivers/barbers/... .
"""
import math
from decimal import Decimal, InvalidOperation

from django.db.models import Q
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

EARTH_RADIUS_KM = 6371.0

# Ordered query-param values → ORM ordering applied to provider lists.
ORDERING_MAP = {
    'rating':      ('-avg_rating', '-total_reviews'),
    'price_asc':   ('hourly_rate', '-avg_rating'),
    'price_desc':  ('-hourly_rate', '-avg_rating'),
    'experience':  ('-years_experience', '-avg_rating'),
    'newest':      ('-id',),
}


# Status transition matrix shared by every booking type.
BOOKING_TRANSITIONS = {
    'consumer': {'pending': ['cancelled']},
    'provider': {
        'pending':     ['confirmed'],
        'confirmed':   ['in_progress'],
        'in_progress': ['completed'],
    },
}


def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points in kilometres."""
    phi1, phi2 = math.radians(float(lat1)), math.radians(float(lat2))
    dphi = math.radians(float(lat2) - float(lat1))
    dlambda = math.radians(float(lon2) - float(lon1))
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


class ProviderListView(generics.ListAPIView):
    """Public, filterable list of a service's available providers.

    Supported query params (all optional):
      search=…        free-text over name/bio
      city=…          case-insensitive city match
      min_rating=4    only providers at/above the given rating
      min_price / max_price
      verified=true   only platform-verified providers
      ordering=rating|price_asc|price_desc|experience|newest
      lat=… & lng=… & radius_km=…   "near me" — sorted by distance
    """
    permission_classes = [AllowAny]
    ordering = ('-is_verified', '-avg_rating', 'hourly_rate')
    model = None
    # Filtering, search and ordering are handled explicitly in get_queryset().
    filter_backends = []

    def get_queryset(self):
        qs = self.model.objects.select_related('user').filter(is_available=True)
        qs = self.apply_common_filters(qs)
        qs = self.filter_qs(qs)
        self._geo = self._geo_point()
        if self._geo:
            return self._apply_geo(qs)
        return qs.order_by(*self._resolve_ordering())

    # ── Filters ───────────────────────────────────────────────────────
    def apply_common_filters(self, qs):
        p = self.request.query_params

        search = p.get('search')
        if search:
            qs = qs.filter(
                Q(user__first_name__icontains=search)
                | Q(user__last_name__icontains=search)
                | Q(user__username__icontains=search)
                | Q(bio__icontains=search)
            )

        city = p.get('city')
        if city:
            qs = qs.filter(user__city__icontains=city)

        min_rating = self._decimal(p.get('min_rating'))
        if min_rating is not None:
            qs = qs.filter(avg_rating__gte=min_rating)

        min_price = self._decimal(p.get('min_price'))
        if min_price is not None:
            qs = qs.filter(hourly_rate__gte=min_price)

        max_price = self._decimal(p.get('max_price'))
        if max_price is not None:
            qs = qs.filter(hourly_rate__lte=max_price)

        if str(p.get('verified', '')).lower() in ('true', '1', 'yes', 'on'):
            qs = qs.filter(is_verified=True)

        return qs

    def filter_qs(self, qs):
        """Hook for per-service query params (skill, area, emergency…)."""
        return qs

    def _resolve_ordering(self):
        ordering = self.request.query_params.get('ordering')
        if ordering in ORDERING_MAP:
            return ORDERING_MAP[ordering]
        return self.ordering

    @staticmethod
    def _decimal(value):
        if value in (None, ''):
            return None
        try:
            return Decimal(str(value))
        except (InvalidOperation, ValueError):
            return None

    # ── Geo ───────────────────────────────────────────────────────────
    def _geo_point(self):
        p = self.request.query_params
        lat, lng = self._decimal(p.get('lat')), self._decimal(p.get('lng'))
        if lat is None or lng is None:
            return None
        radius = self._decimal(p.get('radius_km')) or Decimal('25')
        return (float(lat), float(lng), float(radius))

    def _apply_geo(self, qs):
        """Bounding-box pre-filter, then exact haversine sort within the radius."""
        lat, lng, radius = self._geo
        dlat = radius / 111.0
        dlng = radius / (111.0 * max(math.cos(math.radians(lat)), 0.01))
        qs = qs.filter(
            latitude__isnull=False, longitude__isnull=False,
            latitude__range=(lat - dlat, lat + dlat),
            longitude__range=(lng - dlng, lng + dlng),
        )
        results = []
        for obj in qs:
            dist = haversine_km(lat, lng, obj.latitude, obj.longitude)
            if dist <= radius:
                obj.distance_km = round(dist, 1)
                results.append(obj)
        results.sort(key=lambda o: o.distance_km)
        return results

    # ── Serialisation (geo-aware) ─────────────────────────────────────
    def filter_queryset(self, queryset):
        # When geo sorting returns a plain list, DRF's filter backends can't
        # operate on it — the base filters/ordering have already been applied.
        if isinstance(queryset, list):
            return queryset
        return super().filter_queryset(queryset)

    def get_serializer(self, *args, **kwargs):
        return super().get_serializer(*args, **kwargs)

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        if isinstance(queryset, list):
            page = self.paginate_queryset(queryset)
            if page is not None:
                data = self.get_serializer(page, many=True).data
                return self.get_paginated_response(self._attach_distance(page, data))
            data = self.get_serializer(queryset, many=True).data
            return Response(self._attach_distance(queryset, data))
        return super().list(request, *args, **kwargs)

    def _attach_distance(self, objects, data):
        if not getattr(self, '_geo', None):
            return data
        for obj, item in zip(objects, data):
            if isinstance(item, dict):
                item['distance_km'] = getattr(obj, 'distance_km', None)
        return data


class ProviderDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    model = None

    def get_queryset(self):
        return self.model.objects.select_related('user')


class BookingListCreateView(generics.ListCreateAPIView):
    """Consumers create bookings; both roles list their own."""
    permission_classes = [IsAuthenticated]
    model = None
    provider_field = None
    read_serializer = None
    write_serializer = None

    def get_serializer_class(self):
        return self.write_serializer if self.request.method == 'POST' else self.read_serializer

    def get_queryset(self):
        u = self.request.user
        if u.user_type == 'consumer':
            return self.model.objects.filter(consumer=u).select_related(self.provider_field)
        return self.model.objects.filter(**{self.provider_field: u}).select_related('consumer')

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        error = self._validate_provider(request)
        if error is not None:
            return error
        booking = ser.save()
        return Response(self.read_serializer(booking).data, status=status.HTTP_201_CREATED)

    def _validate_provider(self, request):
        """The target must be a provider of this service, and not the booker."""
        if not self.provider_field:
            return None
        provider_id = request.data.get(self.provider_field)
        if not provider_id:
            return None
        from django.contrib.auth import get_user_model
        try:
            provider = get_user_model().objects.filter(pk=provider_id).first()
        except (TypeError, ValueError):
            provider = None
        if provider is None:
            return Response({'detail': 'Provider not found.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if provider.pk == request.user.pk:
            return Response({'detail': 'You cannot book yourself.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if provider.user_type != 'provider' or provider.service_type != self.provider_field:
            return Response({'detail': 'Selected user is not a provider for this service.'},
                            status=status.HTTP_400_BAD_REQUEST)
        return None


class BookingDetailView(generics.RetrieveUpdateAPIView):
    """Retrieve a booking / advance its status via the shared state machine."""
    permission_classes = [IsAuthenticated]
    model = None
    provider_field = None
    serializer_class_ = None

    def get_serializer_class(self):
        return self.serializer_class_

    def get_queryset(self):
        u = self.request.user
        if u.user_type == 'consumer':
            return self.model.objects.filter(consumer=u)
        return self.model.objects.filter(**{self.provider_field: u})

    def partial_update(self, request, *args, **kwargs):
        booking = self.get_object()
        new_status = request.data.get('status')
        role = 'consumer' if request.user.user_type == 'consumer' else 'provider'
        valid = BOOKING_TRANSITIONS.get(role, {}).get(booking.status, [])
        if new_status not in valid:
            return Response(
                {'detail': f'Cannot move to "{new_status}" from "{booking.status}".'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        booking.status = new_status
        booking.save(update_fields=['status', 'updated_at'])
        return Response(self.get_serializer_class()(booking).data)


class ReviewCreateView(generics.CreateAPIView):
    """Consumer submits a review after a completed booking."""
    permission_classes = [IsAuthenticated]


class ReviewListView(generics.ListAPIView):
    """Public list of reviews for a provider (unpaginated)."""
    permission_classes = [AllowAny]
    pagination_class = None
    model = None

    def get_queryset(self):
        return self.model.objects.filter(
            provider_id=self.kwargs['provider_id']
        ).select_related('reviewer').order_by('-created_at')
