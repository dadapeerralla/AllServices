from django.urls import path

from .views import PlatformOverviewView

urlpatterns = [
    path('overview/', PlatformOverviewView.as_view(), name='analytics-overview'),
]
