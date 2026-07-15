"""Payment API serializers."""

from rest_framework import serializers

from apps.payments.models import Payment


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = (
            "id",
            "order",
            "provider",
            "amount",
            "currency",
            "status",
            "external_id",
            "client_payload",
            "created_at",
            "updated_at",
            "succeeded_at",
        )
        read_only_fields = fields


class FakeWebhookSerializer(serializers.Serializer):
    payment_id = serializers.IntegerField(required=False)
    external_id = serializers.CharField(required=False, allow_blank=False)

    def validate(self, attrs):
        if not attrs.get("payment_id") and not attrs.get("external_id"):
            raise serializers.ValidationError(
                "Provide payment_id and/or external_id."
            )
        return attrs
