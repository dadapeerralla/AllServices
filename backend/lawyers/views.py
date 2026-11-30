from accounts.base_views import (
    BookingDetailView, BookingListCreateView, ProviderDetailView,
    ProviderListView, ReviewCreateView, ReviewListView,
)

from .models import LawyerProfile, LegalConsultation, LegalReview
from .serializers import (
    LawyerProfileSerializer, LegalConsultationCreateSerializer,
    LegalConsultationSerializer, LegalReviewSerializer,
)


class LawyerListView(ProviderListView):
    serializer_class = LawyerProfileSerializer
    model = LawyerProfile

    def filter_qs(self, qs):
        city = self.request.query_params.get('city')
        area = self.request.query_params.get('area')
        if city:
            qs = qs.filter(user__city__icontains=city)
        if area:
            qs = qs.filter(practice_areas__icontains=area)
        return qs


class LawyerDetailView(ProviderDetailView):
    serializer_class = LawyerProfileSerializer
    model = LawyerProfile


class LegalConsultationListCreateView(BookingListCreateView):
    model = LegalConsultation
    provider_field = 'lawyer'
    read_serializer = LegalConsultationSerializer
    write_serializer = LegalConsultationCreateSerializer


class LegalConsultationDetailView(BookingDetailView):
    model = LegalConsultation
    provider_field = 'lawyer'
    serializer_class_ = LegalConsultationSerializer


class LegalReviewCreateView(ReviewCreateView):
    serializer_class = LegalReviewSerializer


class LegalReviewListView(ReviewListView):
    serializer_class = LegalReviewSerializer
    model = LegalReview
