from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import ElectricianBooking, ElectricianProfile, ElectricianReview
from .serializers import (
    ElectricianBookingCreateSerializer, ElectricianBookingSerializer,
    ElectricianProfileSerializer, ElectricianReviewSerializer,
)


class ElectricianListView(ProviderListView):
    serializer_class = ElectricianProfileSerializer
    model = ElectricianProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        emergency = self.request.query_params.get('emergency')
        if city:
            qs = qs.filter(user__city__icontains=city)
        if emergency == 'true':
            qs = qs.filter(available_emergency=True)
        return qs


class ElectricianDetailView(ProviderDetailView):
    serializer_class = ElectricianProfileSerializer
    model = ElectricianProfile


class ElectricianBookingListCreateView(BookingListCreateView):
    model = ElectricianBooking
    provider_field = 'electrician'
    read_serializer = ElectricianBookingSerializer
    write_serializer = ElectricianBookingCreateSerializer


class ElectricianBookingDetailView(BookingDetailView):
    model = ElectricianBooking
    provider_field = 'electrician'
    serializer_class_ = ElectricianBookingSerializer


class ElectricianReviewCreateView(ReviewCreateView):
    serializer_class = ElectricianReviewSerializer


class ElectricianReviewListView(ReviewListView):
    serializer_class = ElectricianReviewSerializer
    model = ElectricianReview
