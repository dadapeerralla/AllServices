from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Favorite
from .serializers import FavoriteSerializer


class FavoriteListCreateView(generics.ListCreateAPIView):
    """List the consumer's saved providers, or save a new one."""
    serializer_class   = FavoriteSerializer
    permission_classes = [IsAuthenticated]
    pagination_class   = None

    def get_queryset(self):
        return Favorite.objects.filter(consumer=self.request.user).select_related('provider')

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        favorite = ser.save()
        return Response(self.get_serializer(favorite).data, status=status.HTTP_201_CREATED)


class FavoriteDestroyView(generics.DestroyAPIView):
    """Remove a saved provider (scoped to the owner)."""
    serializer_class   = FavoriteSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Favorite.objects.filter(consumer=self.request.user)


class FavoriteStatusView(APIView):
    """Whether the current consumer has saved a given provider (for heart toggles)."""
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiResponse(description='Favourite status')},
                   summary='Check favourite status for a provider')
    def get(self, request):
        provider_id = request.query_params.get('provider')
        favorite = Favorite.objects.filter(consumer=request.user, provider_id=provider_id).first()
        return Response({'favorited': favorite is not None, 'id': favorite.pk if favorite else None})
