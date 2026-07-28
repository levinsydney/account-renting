"""Create listing application service."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.catalog.models import Offering
from apps.listings.models import Listing
from common.errors import DomainError


class ListingValidationError(DomainError):
    """Domain validation failure for listing create."""


def _validate_offering(offering: Offering) -> None:
    if not offering.is_active or not offering.game.is_active or not offering.service_type.is_active:
        raise ListingValidationError("Offering is not active.", field="offering_id")


@transaction.atomic
def create_listing(
    *,
    seller: AbstractBaseUser,
    offering: Offering,
    title: str,
    description: str,
    rent: Decimal,
    deposit: Decimal,
    rental_days: int,
) -> Listing:
    _validate_offering(offering)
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
        raise ListingValidationError("Rental days must be at least 1.", field="rental_days")

    return Listing.objects.create(
        seller=seller,
        offering=offering,
        title=title,
        description=description,
        rent=rent,
        deposit=deposit,
        rental_days=rental_days,
        status=Listing.Status.PENDING_REVIEW,
    )
