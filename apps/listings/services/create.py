"""Create listing application service."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.catalog.errors import CatalogValidationError
from apps.catalog.models import Offering
from apps.catalog.services.publish_schema import (
    effective_listing_schema,
    validate_listing_attributes,
)
from apps.catalog.services.resolve_offering import (
    assert_offering_publishable,
    resolve_active_offering,
)
from apps.listings.models import Listing
from common.errors import DomainError


class ListingValidationError(DomainError):
    """Domain validation failure for listing create (money / create-only rules)."""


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
        offering = assert_offering_publishable(offering)

    _validate_money(rent=rent, deposit=deposit, rental_days=rental_days)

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


# Re-export for any remaining imports that expected resolve here (prefer catalog).
__all__ = [
    "ListingValidationError",
    "CatalogValidationError",
    "create_listing",
]
