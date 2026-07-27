"""Listing serializers."""

from decimal import Decimal

from rest_framework import serializers

from apps.catalog.api.serializers import OfferingSerializer
from apps.listings.models import Listing


class ListingSerializer(serializers.ModelSerializer):
    offering = OfferingSerializer(read_only=True)

    class Meta:
        model = Listing
        fields = (
            "id",
            "seller",
            "offering",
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


class ListingCreateSerializer(serializers.Serializer):
    offering_id = serializers.IntegerField()
    title = serializers.CharField(max_length=200)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    rent = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    deposit = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.00"))
    rental_days = serializers.IntegerField(min_value=1)
    attributes = serializers.JSONField(required=False, default=dict)
