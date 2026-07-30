"""Listing serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.catalog.api.serializers import OfferingSerializer
from apps.listings.models import Listing


class ListingSerializer(serializers.ModelSerializer):
    offering = OfferingSerializer(read_only=True)
    # Seller/buyer-facing identity without saying "offering" is the product concept
    game = serializers.SerializerMethodField()
    service_type = serializers.SerializerMethodField()

    class Meta:
        model = Listing
        fields = (
            "id",
            "seller",
            "offering",
            "game",
            "service_type",
            "title",
            "description",
            "rent",
            "deposit",
            "rental_days",
            "attributes",
            "status",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_game(self, obj: Listing) -> dict:
        g = obj.offering.game
        return {"id": g.id, "slug": g.slug, "name": g.name}

    def get_service_type(self, obj: Listing) -> dict:
        st = obj.offering.service_type
        return {"id": st.id, "code": st.code, "name": st.name}


class ListingCreateSerializer(serializers.Serializer):
    """Seller publish: game + hall. offering_id is deprecated bridge only."""

    game_id = serializers.IntegerField(required=False)
    service_type = serializers.CharField(required=False, default="account_rental")
    offering_id = serializers.IntegerField(required=False)
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    rent = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    deposit = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.00"))
    rental_days = serializers.IntegerField(min_value=1)
    attributes = serializers.DictField(required=False, default=dict)

    def validate(self, attrs):
        has_game = attrs.get("game_id") is not None
        has_offering = attrs.get("offering_id") is not None
        if not has_game and not has_offering:
            raise serializers.ValidationError(
                {"game_id": "Provide game_id (and optional service_type hall)."}
            )
        if has_game and has_offering:
            raise serializers.ValidationError(
                {"game_id": "Pass game_id or offering_id, not both."}
            )
        return attrs

