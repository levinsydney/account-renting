"""Order serializers."""

from rest_framework import serializers

from apps.orders.models import Order


class OrderSerializer(serializers.ModelSerializer):
    """Includes pay_total (rent + handling_fee + deposit) for display; no gateway charge."""

    pay_total = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "listing",
            "buyer",
            "seller",
            "rent",
            "deposit",
            "handling_fee_amount",
            "pay_total",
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

    def get_pay_total(self, obj: Order) -> str:
        total = obj.rent + obj.handling_fee_amount + obj.deposit
        return f"{total:.2f}"


class OrderCreateSerializer(serializers.Serializer):
    listing_id = serializers.IntegerField()
