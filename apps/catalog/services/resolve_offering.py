"""Resolve seller hall + game to an active Offering (ADR 0012 / 0017)."""

from __future__ import annotations

from apps.catalog.errors import CatalogValidationError
from apps.catalog.models import Game, Offering, ServiceType


def resolve_active_offering(*, game_id: int, service_type: str) -> Offering:
    """Map hall (service type code) + game to an active Offering.

    Raises CatalogValidationError with field game_id or service_type.
    """
    try:
        game = Game.objects.get(pk=game_id)
    except Game.DoesNotExist as exc:
        raise CatalogValidationError("Game not found.", field="game_id") from exc

    try:
        st = ServiceType.objects.get(code=service_type)
    except ServiceType.DoesNotExist as exc:
        raise CatalogValidationError(
            "Service type (hall) not found.", field="service_type"
        ) from exc

    if not game.is_active:
        raise CatalogValidationError(
            "Game is not available for publish.", field="game_id"
        )
    if not st.is_active:
        raise CatalogValidationError(
            "Service type (hall) is not available.", field="service_type"
        )

    try:
        offering = Offering.objects.select_related("game", "service_type").get(
            game=game,
            service_type=st,
        )
    except Offering.DoesNotExist as exc:
        raise CatalogValidationError(
            "This game is not available for the selected hall.",
            field="game_id",
        ) from exc

    return assert_offering_publishable(offering)


def assert_offering_publishable(offering: Offering) -> Offering:
    """Ensure Offering and its Game/ServiceType are active (deprecated offering= bridge)."""
    if (
        not offering.is_active
        or not offering.game.is_active
        or not offering.service_type.is_active
    ):
        raise CatalogValidationError(
            "This game is not available for the selected hall.",
            field="game_id",
        )
    return offering
