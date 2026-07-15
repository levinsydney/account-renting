"""Order serializers."""

from rest_framework import serializers

from apps.orders.models import Order


class OrderSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = (
            "id",
            "listing",
            "buyer",
            "seller",
            "rent",
            "deposit",
            "rental_days",
            "status",
            "paid_at",
            "ends_at",
            "buyer_confirmed_at",
            "seller_confirmed_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields


class OrderCreateSerializer(serializers.Serializer):
    listing_id = serializers.IntegerField()
