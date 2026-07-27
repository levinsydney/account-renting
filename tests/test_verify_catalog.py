"""Tests for the verify_catalog management command service (issue 004)."""

import pytest

from apps.catalog.models import Game, Offering, ServiceType
from apps.catalog.services.verify_catalog import verify_catalog


@pytest.mark.django_db
def test_verify_catalog_clean_when_complete() -> None:
    """No gaps when every active game/service type has an active offering."""
    game = Game.objects.create(slug="g1", name="G1", is_active=True)
    st = ServiceType.objects.create(code="account_rental", name="Account rental", is_active=True)
    Offering.objects.create(game=game, service_type=st, is_active=True)

    result = verify_catalog()

    assert result.is_clean
    assert result.gaps == []


@pytest.mark.django_db
def test_verify_catalog_gap_when_active_game_has_no_offering() -> None:
    Game.objects.create(slug="orphan_game", name="Orphan", is_active=True)

    result = verify_catalog()

    assert not result.is_clean
    assert len(result.gaps) == 1
    assert result.gaps[0].check == "active_game_has_offering"
    assert result.gaps[0].identifier == "orphan_game"


@pytest.mark.django_db
def test_verify_catalog_gap_when_active_service_type_has_no_offering() -> None:
    ServiceType.objects.create(code="orphan_st", name="Orphan ST", is_active=True)

    result = verify_catalog()

    assert not result.is_clean
    assert len(result.gaps) == 1
    assert result.gaps[0].check == "active_service_type_has_offering"
    assert result.gaps[0].identifier == "orphan_st"


@pytest.mark.django_db
def test_verify_catalog_gap_when_offering_references_inactive_game() -> None:
    game = Game.objects.create(slug="g1", name="G1", is_active=False)
    st = ServiceType.objects.create(code="account_rental", name="ST", is_active=True)
    Offering.objects.create(game=game, service_type=st, is_active=True)

    result = verify_catalog()

    assert not result.is_clean
    stale_gaps = [g for g in result.gaps if g.check == "no_stale_offering_chain"]
    assert len(stale_gaps) == 1
    assert "inactive game" in stale_gaps[0].detail


@pytest.mark.django_db
def test_verify_catalog_gap_when_offering_references_inactive_service_type() -> None:
    game = Game.objects.create(slug="g1", name="G1", is_active=True)
    st = ServiceType.objects.create(code="account_rental", name="ST", is_active=False)
    Offering.objects.create(game=game, service_type=st, is_active=True)

    result = verify_catalog()

    assert not result.is_clean
    stale_gaps = [g for g in result.gaps if g.check == "no_stale_offering_chain"]
    assert len(stale_gaps) == 1
    assert "inactive service type" in stale_gaps[0].detail
