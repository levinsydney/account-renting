"""Create listing application service."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing
from common.errors import DomainError


class ListingValidationError(DomainError):
    """Domain validation failure for listing create."""


def resolve_active_offering(*, game_id: int, service_type: str) -> Offering:
    """Resolve hall (service type code) + game to an active Offering.

    Raises ListingValidationError with field game_id or service_type.
    """
    try:
        game = Game.objects.get(pk=game_id)
    except Game.DoesNotExist as exc:
        raise ListingValidationError("Game not found.", field="game_id") from exc

    try:
        st = ServiceType.objects.get(code=service_type)
    except ServiceType.DoesNotExist as exc:
        raise ListingValidationError(
            "Service type (hall) not found.", field="service_type"
        ) from exc

    if not game.is_active:
        raise ListingValidationError(
            "Game is not available for publish.", field="game_id"
        )
    if not st.is_active:
        raise ListingValidationError(
            "Service type (hall) is not available.", field="service_type"
        )

    try:
        offering = Offering.objects.select_related("game", "service_type").get(
            game=game,
            service_type=st,
        )
    except Offering.DoesNotExist as exc:
        raise ListingValidationError(
            "This game is not available for the selected hall.",
            field="game_id",
        ) from exc

    if not offering.is_active:
        raise ListingValidationError(
            "This game is not available for the selected hall.",
            field="game_id",
        )
    return offering


def _validate_money(*, rent: Decimal, deposit: Decimal, rental_days: int) -> None:
    if rent <= 0:
        raise ListingValidationError("Rent must be greater than zero.", field="rent")
    if deposit < rent:
        raise ListingValidationError(
            "Deposit must be at least 1× the rent.", field="deposit"
        )
    if deposit > rent * 5:
        raise ListingValidationError(
            "Deposit cannot exceed 5× the rent.", field="deposit"
        )
    if rental_days < 1:
        raise ListingValidationError(
            "Rental days must be at least 1.", field="rental_days"
        )


@transaction.atomic
def create_listing(
    *,
    seller: AbstractBaseUser,
    title: str,
    description: str,
    rent: Decimal,
    deposit: Decimal,
    rental_days: int,
    game_id: int | None = None,
    service_type: str = "account_rental",
    offering: Offering | None = None,
    attributes: dict | None = None,
) -> Listing:
    """Create a pending_review listing.

    Primary path: ``game_id`` + ``service_type`` (hall code) resolves Offering.
    Deprecated: pass ``offering`` directly (internal/tests/bridge).
    """
    if offering is not None and game_id is not None:
        raise ListingValidationError(
            "Pass game_id+service_type or offering, not both.",
            field="game_id",
        )
    if offering is None:
        if game_id is None:
            raise ListingValidationError("game_id is required.", field="game_id")
        offering = resolve_active_offering(
            game_id=game_id, service_type=service_type
        )
    else:
        # Deprecated bridge: validate matrix flags the same way
        if (
            not offering.is_active
            or not offering.game.is_active
            or not offering.service_type.is_active
        ):
            raise ListingValidationError(
                "This game is not available for the selected hall.",
                field="game_id",
            )

    _validate_money(rent=rent, deposit=deposit, rental_days=rental_days)

    from apps.catalog.services.publish_schema import (
        effective_listing_schema,
        validate_listing_attributes,
    )

    schema = effective_listing_schema(offering)
    cleaned_attrs = validate_listing_attributes(attributes, schema)

    return Listing.objects.create(
        seller=seller,
        offering=offering,
        title=title,
        description=description,
        rent=rent,
        deposit=deposit,
        rental_days=rental_days,
        attributes=cleaned_attrs,
        status=Listing.Status.PENDING_REVIEW,
    )

