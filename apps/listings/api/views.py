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
from apps.listings.services.create import ListingValidationError, create_listing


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
        try:
            offering = Offering.objects.select_related("game", "service_type").get(
                pk=data["offering_id"]
            )
        except Offering.DoesNotExist as exc:
            raise ValidationError({"offering_id": "Offering not found."}) from exc
        try:
            listing = create_listing(
                seller=request.user,
                offering=offering,
                title=data["title"],
                description=data.get("description", ""),
                rent=data["rent"],
                deposit=data["deposit"],
                rental_days=data["rental_days"],
            )
        except ListingValidationError as exc:
            field = exc.field or "non_field_errors"
            raise ValidationError({field: [exc.message]}) from exc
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
