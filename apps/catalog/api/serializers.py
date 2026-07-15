"""Catalog API serializers."""

from rest_framework import serializers

from apps.catalog.models import Game, Offering, ServiceType


class GameSerializer(serializers.ModelSerializer):
    class Meta:
        model = Game
        fields = ("id", "slug", "name", "is_active")


class ServiceTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ServiceType
        fields = ("id", "code", "name", "is_active")


class OfferingSerializer(serializers.ModelSerializer):
    game = GameSerializer(read_only=True)
    service_type = ServiceTypeSerializer(read_only=True)

    class Meta:
        model = Offering
        fields = ("id", "game", "service_type", "is_active", "notes")
