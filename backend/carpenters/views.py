from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import CarpenterBooking, CarpenterProfile, CarpenterReview
from .serializers import (
    CarpenterBookingCreateSerializer, CarpenterBookingSerializer,
    CarpenterProfileSerializer, CarpenterReviewSerializer,
)


class CarpenterListView(ProviderListView):
    serializer_class = CarpenterProfileSerializer
    model = CarpenterProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        if city:
            qs = qs.filter(user__city__icontains=city)
        return qs


class CarpenterDetailView(ProviderDetailView):
    serializer_class = CarpenterProfileSerializer
    model = CarpenterProfile


class CarpenterBookingListCreateView(BookingListCreateView):
    model = CarpenterBooking
    provider_field = 'carpenter'
    read_serializer = CarpenterBookingSerializer
    write_serializer = CarpenterBookingCreateSerializer


class CarpenterBookingDetailView(BookingDetailView):
    model = CarpenterBooking
    provider_field = 'carpenter'
    serializer_class_ = CarpenterBookingSerializer


class CarpenterReviewCreateView(ReviewCreateView):
    serializer_class = CarpenterReviewSerializer


class CarpenterReviewListView(ReviewListView):
    serializer_class = CarpenterReviewSerializer
    model = CarpenterReview
