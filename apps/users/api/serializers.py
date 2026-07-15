"""Auth and profile serializers."""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

User = get_user_model()


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, max_length=128)

    def validate_username(self, value: str) -> str:
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("A user with that username already exists.")
        return value

    def validate_password(self, value: str) -> str:
        validate_password(value)
        return value


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "username", "is_staff", "date_joined")
        read_only_fields = fields


class PersonalSummarySerializer(serializers.Serializer):
    active_listings_count = serializers.IntegerField()
    open_orders_as_buyer = serializers.IntegerField()
    open_orders_as_seller = serializers.IntegerField()
    balance = serializers.DecimalField(max_digits=12, decimal_places=2)
