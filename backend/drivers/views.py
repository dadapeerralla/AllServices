from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import DriverBooking, DriverProfile, DriverReview
from .serializers import (
    DriverBookingCreateSerializer, DriverBookingSerializer,
    DriverProfileSerializer, DriverReviewSerializer,
)


class DriverListView(ProviderListView):
    """Browse available drivers."""
    serializer_class = DriverProfileSerializer
    model = DriverProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        if city:
            qs = qs.filter(user__city__icontains=city)
        return qs


class DriverDetailView(ProviderDetailView):
    """Driver profile detail."""
    serializer_class = DriverProfileSerializer
    model = DriverProfile


class DriverBookingListCreateView(BookingListCreateView):
    """
    GET  — Consumer sees their bookings; Driver sees their jobs.
    POST — Consumer creates a booking (picks a driver, trip type, date).
    """
    model = DriverBooking
    provider_field = 'driver'
    read_serializer = DriverBookingSerializer
    write_serializer = DriverBookingCreateSerializer


class DriverBookingDetailView(BookingDetailView):
    """PATCH status: consumer cancels; driver confirms → starts → completes."""
    model = DriverBooking
    provider_field = 'driver'
    serializer_class_ = DriverBookingSerializer


class DriverReviewCreateView(ReviewCreateView):
    serializer_class = DriverReviewSerializer


class DriverReviewListView(ReviewListView):
    serializer_class = DriverReviewSerializer
    model = DriverReview
