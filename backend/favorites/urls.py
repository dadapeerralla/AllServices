from django.urls import path

from .views import FavoriteDestroyView, FavoriteListCreateView, FavoriteStatusView

urlpatterns = [
    path('',            FavoriteListCreateView.as_view(), name='favorite-list'),
    path('status/',     FavoriteStatusView.as_view(),     name='favorite-status'),
    path('<int:pk>/',   FavoriteDestroyView.as_view(),    name='favorite-delete'),
]
