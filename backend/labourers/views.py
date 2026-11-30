from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import LabourBooking, LabourerProfile, LabourReview
from .serializers import (
    LabourBookingCreateSerializer, LabourBookingSerializer,
    LabourerProfileSerializer, LabourReviewSerializer,
)


class LabourerListView(ProviderListView):
    serializer_class = LabourerProfileSerializer
    model = LabourerProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        skill = self.request.query_params.get('skill')
        if city:
            qs = qs.filter(user__city__icontains=city)
        if skill:
            qs = qs.filter(skills__icontains=skill)
        return qs


class LabourerDetailView(ProviderDetailView):
    serializer_class = LabourerProfileSerializer
    model = LabourerProfile


class LabourBookingListCreateView(BookingListCreateView):
    model = LabourBooking
    provider_field = 'labourer'
    read_serializer = LabourBookingSerializer
    write_serializer = LabourBookingCreateSerializer


class LabourBookingDetailView(BookingDetailView):
    model = LabourBooking
    provider_field = 'labourer'
    serializer_class_ = LabourBookingSerializer


class LabourReviewCreateView(ReviewCreateView):
    serializer_class = LabourReviewSerializer


class LabourReviewListView(ReviewListView):
    serializer_class = LabourReviewSerializer
    model = LabourReview
