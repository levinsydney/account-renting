"""Create listing application service."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import Q

from apps.catalog.models import AttributeDefinition, Offering
from apps.listings.models import Listing
from common.errors import DomainError


class ListingValidationError(DomainError):
    """Domain validation failure for listing create."""


def _validate_offering(offering: Offering) -> None:
    if not offering.is_active or not offering.game.is_active or not offering.service_type.is_active:
        raise ListingValidationError("Offering is not active.", field="offering_id")


def _validate_attributes(*, offering: Offering, attributes: dict) -> None:
    """Validate listing attributes against active AttributeDefinition rows.

    A listing inherits definitions from both its game and its service type
    (the union). Unknown keys, missing required, wrong types, and values
    outside allowed_values are all rejected (strict validation).
    """
    definitions = AttributeDefinition.objects.filter(
        Q(scope="game", game=offering.game)
        | Q(scope="service_type", service_type=offering.service_type),
        is_active=True,
    )
    def_map = {d.key: d for d in definitions}

    unknown = set(attributes.keys()) - set(def_map.keys())
    if unknown:
        raise ListingValidationError(
            f"Unknown attribute keys: {', '.join(sorted(unknown))}.",
            field="attributes",
        )

    missing = [d.key for d in definitions if d.is_required and d.key not in attributes]
    if missing:
        raise ListingValidationError(
            f"Missing required attributes: {', '.join(sorted(missing))}.",
            field="attributes",
        )

    for key, value in attributes.items():
        _validate_attribute_value(def_map[key], value)


def _validate_attribute_value(definition: AttributeDefinition, value) -> None:
    key = definition.key
    vt = definition.value_type
    if vt == "string" and not isinstance(value, str):
        raise ListingValidationError(f"Attribute '{key}' must be a string.", field="attributes")
    if vt == "integer" and (not isinstance(value, int) or isinstance(value, bool)):
        raise ListingValidationError(f"Attribute '{key}' must be an integer.", field="attributes")
    if vt == "boolean" and not isinstance(value, bool):
        raise ListingValidationError(f"Attribute '{key}' must be a boolean.", field="attributes")
    if vt == "decimal" and not isinstance(value, (str, int, float)):
        raise ListingValidationError(f"Attribute '{key}' must be a number.", field="attributes")
    if definition.allowed_values and value not in definition.allowed_values:
        raise ListingValidationError(
            f"Attribute '{key}' value '{value}' is not in allowed values.",
            field="attributes",
        )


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
    attributes: dict | None = None,
) -> Listing:
    _validate_offering(offering)
    if rent <= 0:
        raise ListingValidationError("Rent must be greater than zero.", field="rent")
    if deposit < 0:
        raise ListingValidationError("Deposit cannot be negative.", field="deposit")
    if rental_days < 1:
        raise ListingValidationError("Rental days must be at least 1.", field="rental_days")
    if attributes is None:
        attributes = {}
    _validate_attributes(offering=offering, attributes=attributes)

    return Listing.objects.create(
        seller=seller,
        offering=offering,
        title=title,
        description=description,
        rent=rent,
        deposit=deposit,
        rental_days=rental_days,
        attributes=attributes,
        status=Listing.Status.PENDING_REVIEW,
    )
