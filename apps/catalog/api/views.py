"""Catalog list endpoints (public read of active rows)."""

from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny

from apps.catalog.api.serializers import (
    GameSerializer,
    OfferingSerializer,
    ServiceTypeSerializer,
)
from apps.catalog.selectors import active_games, active_offerings, active_service_types


class GameListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = GameSerializer

    def get_queryset(self):
        return active_games()


class ServiceTypeListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ServiceTypeSerializer

    def get_queryset(self):
        return active_service_types()


class OfferingListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = OfferingSerializer

    def get_queryset(self):
        return active_offerings()
