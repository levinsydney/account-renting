"""Tests for the setup_game management command service (issue 003)."""

import pytest

from apps.catalog.models import Game, Offering, ServiceType
from apps.catalog.services.setup_game import setup_game


@pytest.mark.django_db
def test_setup_game_creates_game_and_offering() -> None:
    ServiceType.objects.create(code="account_rental", name="Account rental")

    result = setup_game(
        slug="new_game",
        name="New Game",
        service_type_codes=["account_rental"],
    )

    assert result.game_created is True
    assert result.game.slug == "new_game"
    assert result.game.name == "New Game"
    assert result.game.is_active is True

    assert len(result.offerings) == 1
    offering, created = result.offerings[0]
    assert created is True
    assert offering.game_id == result.game.pk
    assert offering.service_type.code == "account_rental"
    assert offering.is_active is True


@pytest.mark.django_db
def test_setup_game_is_idempotent() -> None:
    ServiceType.objects.create(code="account_rental", name="Account rental")

    setup_game(slug="new_game", name="New Game", service_type_codes=["account_rental"])
    result = setup_game(slug="new_game", name="New Game", service_type_codes=["account_rental"])

    assert result.game_created is False
    assert all(not created for _, created in result.offerings)
    assert Game.objects.count() == 1
    assert Offering.objects.count() == 1


@pytest.mark.django_db
def test_setup_game_unknown_service_type_raises() -> None:
    with pytest.raises(ValueError, match="not found"):
        setup_game(
            slug="new_game",
            name="New Game",
            service_type_codes=["nonexistent"],
        )
    # Nothing was created (transaction rolled back)
    assert Game.objects.count() == 0


@pytest.mark.django_db
def test_setup_game_multiple_service_types() -> None:
    ServiceType.objects.create(code="account_rental", name="Account rental")
    ServiceType.objects.create(code="companion", name="Companion")

    result = setup_game(
        slug="new_game",
        name="New Game",
        service_type_codes=["account_rental", "companion"],
    )

    assert len(result.offerings) == 2
    codes = {offering.service_type.code for offering, _ in result.offerings}
    assert codes == {"account_rental", "companion"}
    assert Offering.objects.filter(game=result.game).count() == 2
