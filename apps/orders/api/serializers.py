"""Order serializers."""

from rest_framework import serializers

from apps.orders.models import Order


class OrderSerializer(serializers.ModelSerializer):
    """Includes pay_total (rent + handling_fee + deposit) and active QR URL."""

    pay_total = serializers.SerializerMethodField()
    login_qr_url = serializers.SerializerMethodField()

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
            "seller_acked_at",
            "buyer_confirmed_at",
            "seller_confirmed_at",
            "asset_verification_started_at",
            "login_deadline_at",
            "login_qr_url",
            "force_cancel_reason",
            "refunded_at",
            "created_at",
            "updated_at",
        )
        read_only_fields = fields

    def get_pay_total(self, obj: Order) -> str:
        total = obj.rent + obj.handling_fee_amount + obj.deposit
        return f"{total:.2f}"

    def get_login_qr_url(self, obj: Order) -> str | None:
        active_qr = obj.login_qr_assets.filter(is_active=True).first()
        if active_qr and active_qr.image:
            request = self.context.get("request")
            if request:
                return request.build_absolute_uri(active_qr.image.url)
            return active_qr.image.url
        return None


class OrderCreateSerializer(serializers.Serializer):
    listing_id = serializers.IntegerField()
