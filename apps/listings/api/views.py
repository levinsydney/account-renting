"""Listing HTTP adapters."""

from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Offering
from apps.listings.api.serializers import ListingCreateSerializer, ListingSerializer
from apps.listings.models import Listing
from apps.listings.selectors import active_listings, listings_for_seller
from apps.listings.services.create import create_listing


class ListingListCreateView(APIView):
    """GET active listings (public); POST create as seller."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request: Request) -> Response:
        qs = active_listings()
        return Response(ListingSerializer(qs, many=True).data)

    def post(self, request: Request) -> Response:
        serializer = ListingCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        kwargs = dict(
            seller=request.user,
            title=data["title"],
            description=data.get("description", ""),
            rent=data["rent"],
            deposit=data["deposit"],
            rental_days=data["rental_days"],
            attributes=data.get("attributes") or {},
        )
        if data.get("game_id") is not None:
            kwargs["game_id"] = data["game_id"]
            kwargs["service_type"] = data.get("service_type") or "account_rental"
        else:
            # Deprecated bridge: offering_id → Offering instance
            try:
                offering = Offering.objects.select_related("game", "service_type").get(
                    pk=data["offering_id"]
                )
            except Offering.DoesNotExist as exc:
                raise ValidationError({"offering_id": "Offering not found."}) from exc
            kwargs["offering"] = offering
        listing = create_listing(**kwargs)
        return Response(ListingSerializer(listing).data, status=status.HTTP_201_CREATED)



class ListingDetailView(RetrieveAPIView):
    """Public detail for active listings only."""

    permission_classes = [AllowAny]
    serializer_class = ListingSerializer
    queryset = active_listings()


class ListingMineView(ListAPIView):
    """Seller's own listings (any status)."""

    permission_classes = [IsAuthenticated]
    serializer_class = ListingSerializer

    def get_queryset(self):
        return listings_for_seller(self.request.user)
