from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import BarberBooking, BarberProfile, BarberReview
from .serializers import (
    BarberBookingCreateSerializer, BarberBookingSerializer,
    BarberProfileSerializer, BarberReviewSerializer,
)


class BarberListView(ProviderListView):
    serializer_class = BarberProfileSerializer
    model = BarberProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        if city:
            qs = qs.filter(user__city__icontains=city)
        return qs


class BarberDetailView(ProviderDetailView):
    serializer_class = BarberProfileSerializer
    model = BarberProfile


class BarberBookingListCreateView(BookingListCreateView):
    model = BarberBooking
    provider_field = 'barber'
    read_serializer = BarberBookingSerializer
    write_serializer = BarberBookingCreateSerializer


class BarberBookingDetailView(BookingDetailView):
    model = BarberBooking
    provider_field = 'barber'
    serializer_class_ = BarberBookingSerializer


class BarberReviewCreateView(ReviewCreateView):
    serializer_class = BarberReviewSerializer


class BarberReviewListView(ReviewListView):
    serializer_class = BarberReviewSerializer
    model = BarberReview
