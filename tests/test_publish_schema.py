"""Phase D ticket 02 — effective publish schema + attribute validation on create_listing."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Offering
from apps.catalog.services.publish_schema import (
    effective_listing_schema,
    validate_listing_attributes,
)
from apps.listings.models import Listing
from apps.catalog.errors import CatalogValidationError
from apps.listings.services.create import create_listing

User = get_user_model()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="schema_seller", password="secure-pass-123")


@pytest.fixture
def rental_offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.select_related("game", "service_type").get(
        game__slug="delta_force",
        service_type__code="account_rental",
    )


def test_merge_precedence_offering_over_game_over_service(rental_offering) -> None:
    st = rental_offering.service_type
    game = rental_offering.game
    st.listing_schema = [
        {"key": "rank", "label": "Rank ST", "type": "string", "required": False},
        {"key": "hav_coin", "label": "Coins ST", "type": "integer", "required": True},
    ]
    st.save()
    game.listing_schema = [
        {"key": "hav_coin", "label": "Coins Game", "type": "integer", "required": True, "min": 0},
        {"key": "skin", "label": "Skin", "type": "enum", "required": False, "options": ["A", "B"]},
    ]
    game.save()
    rental_offering.listing_schema_override = [
        {"key": "hav_coin", "label": "哈夫币", "type": "integer", "required": True, "min": 100},
    ]
    rental_offering.save()

    schema = effective_listing_schema(rental_offering)
    by_key = {f["key"]: f for f in schema}
    assert by_key["hav_coin"]["label"] == "哈夫币"
    assert by_key["hav_coin"]["min"] == 100
    assert by_key["rank"]["label"] == "Rank ST"
    assert by_key["skin"]["options"] == ["A", "B"]


def test_validate_required_and_types(rental_offering) -> None:
    schema = [
        {"key": "hav_coin", "label": "Coins", "type": "integer", "required": True, "min": 0},
        {"key": "tier", "label": "Tier", "type": "enum", "required": False, "options": ["S", "A"]},
    ]
    with pytest.raises(CatalogValidationError) as exc:
        validate_listing_attributes({}, schema)
    assert exc.value.field == "attributes.hav_coin"

    with pytest.raises(CatalogValidationError) as exc:
        validate_listing_attributes({"hav_coin": "nope"}, schema)
    assert exc.value.field == "attributes.hav_coin"

    with pytest.raises(CatalogValidationError) as exc:
        validate_listing_attributes({"hav_coin": 1, "tier": "Z"}, schema)
    assert exc.value.field == "attributes.tier"

    with pytest.raises(CatalogValidationError) as exc:
        validate_listing_attributes({"hav_coin": 1, "extra": 1}, schema)
    assert "unknown" in exc.value.message.lower() or exc.value.field == "attributes.extra"

    cleaned = validate_listing_attributes({"hav_coin": 10, "tier": "S"}, schema)
    assert cleaned == {"hav_coin": 10, "tier": "S"}


@pytest.mark.django_db
def test_create_listing_stores_validated_attributes(seller, rental_offering) -> None:
    rental_offering.service_type.listing_schema = [
        {"key": "hav_coin", "label": "哈夫币", "type": "integer", "required": True, "min": 0},
    ]
    rental_offering.service_type.save()

    listing = create_listing(
        seller=seller,
        game_id=rental_offering.game_id,
        service_type="account_rental",
        title="With attrs",
        description="",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        attributes={"hav_coin": 1_000_000},
    )
    listing.refresh_from_db()
    assert listing.attributes == {"hav_coin": 1_000_000}
    assert listing.status == Listing.Status.PENDING_REVIEW


@pytest.mark.django_db
def test_create_listing_rejects_bad_attributes(seller, rental_offering) -> None:
    rental_offering.service_type.listing_schema = [
        {"key": "hav_coin", "label": "哈夫币", "type": "integer", "required": True},
    ]
    rental_offering.service_type.save()

    with pytest.raises(CatalogValidationError) as exc:
        create_listing(
            seller=seller,
            game_id=rental_offering.game_id,
            service_type="account_rental",
            title="Bad",
            description="",
            rent=Decimal("10.00"),
            deposit=Decimal("20.00"),
            rental_days=1,
            attributes={},
        )
    assert exc.value.field == "attributes.hav_coin"


@pytest.mark.django_db
def test_empty_schema_allows_empty_attributes(seller, rental_offering) -> None:
    listing = create_listing(
        seller=seller,
        game_id=rental_offering.game_id,
        service_type="account_rental",
        title="No schema",
        description="",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        attributes={},
    )
    assert listing.attributes == {}
