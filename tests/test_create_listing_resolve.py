"""Phase D ticket 01 — create_listing resolves game + hall (service type)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing
from apps.catalog.errors import CatalogValidationError
from apps.listings.services.create import ListingValidationError, create_listing

User = get_user_model()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="pub_seller", password="secure-pass-123")


@pytest.fixture
def rental_offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.select_related("game", "service_type").get(
        game__slug="delta_force",
        service_type__code="account_rental",
    )


def _create(seller, game_id: int, service_type: str = "account_rental", **kwargs):
    defaults = dict(
        title="Pub listing",
        description="desc",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=2,
    )
    defaults.update(kwargs)
    return create_listing(
        seller=seller,
        game_id=game_id,
        service_type=service_type,
        **defaults,
    )


@pytest.mark.django_db
def test_create_listing_resolves_active_offering(seller, rental_offering) -> None:
    listing = _create(seller, rental_offering.game_id, "account_rental")
    assert listing.status == Listing.Status.PENDING_REVIEW
    assert listing.offering_id == rental_offering.pk
    assert listing.seller_id == seller.pk
    assert listing.rent == Decimal("10.00")


@pytest.mark.django_db
def test_create_listing_rejects_inactive_offering(seller, rental_offering) -> None:
    rental_offering.is_active = False
    rental_offering.save(update_fields=["is_active"])
    with pytest.raises(CatalogValidationError, match="not available") as exc:
        _create(seller, rental_offering.game_id)
    assert exc.value.field in ("game_id", "service_type")


@pytest.mark.django_db
def test_create_listing_rejects_inactive_game(seller, rental_offering) -> None:
    game = rental_offering.game
    game.is_active = False
    game.save(update_fields=["is_active"])
    with pytest.raises(CatalogValidationError) as exc:
        _create(seller, game.pk)
    assert exc.value.field in ("game_id", "service_type")


@pytest.mark.django_db
def test_create_listing_rejects_unknown_game(seller, rental_offering) -> None:
    with pytest.raises(CatalogValidationError) as exc:
        _create(seller, game_id=999_999)
    assert exc.value.field == "game_id"


@pytest.mark.django_db
def test_create_listing_rejects_unknown_service_type(seller, rental_offering) -> None:
    with pytest.raises(CatalogValidationError) as exc:
        _create(seller, rental_offering.game_id, service_type="no_such_hall")
    assert exc.value.field == "service_type"


@pytest.mark.django_db
def test_create_listing_rejects_missing_matrix_pair(seller, rental_offering) -> None:
    companion = ServiceType.objects.create(code="companion", name="Companion", is_active=True)
    # Game exists but no Offering for companion
    with pytest.raises(CatalogValidationError) as exc:
        _create(seller, rental_offering.game_id, service_type="companion")
    assert exc.value.field in ("game_id", "service_type")
    assert not Listing.objects.filter(seller=seller).exists()
    # silence unused if linter
    assert companion.pk


@pytest.mark.django_db
def test_create_listing_deposit_bounds_still_apply(seller, rental_offering) -> None:
    with pytest.raises(ListingValidationError, match="1×") as exc:
        _create(seller, rental_offering.game_id, deposit=Decimal("5.00"))
    assert exc.value.field == "deposit"
