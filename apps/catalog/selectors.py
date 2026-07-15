"""Read queries for catalog."""

from django.db.models import QuerySet

from apps.catalog.models import Game, Offering, ServiceType


def active_games() -> QuerySet[Game]:
    return Game.objects.filter(is_active=True)


def active_service_types() -> QuerySet[ServiceType]:
    return ServiceType.objects.filter(is_active=True)


def active_offerings() -> QuerySet[Offering]:
    return (
        Offering.objects.filter(
            is_active=True,
            game__is_active=True,
            service_type__is_active=True,
        )
        .select_related("game", "service_type")
    )
