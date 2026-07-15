"""Catalog seams (ticket 03): models, seed fixture, public list APIs."""

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Game, Offering, ServiceType


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.mark.django_db
def test_loaddata_delta_force_creates_offering() -> None:
    call_command("loaddata", "delta_force")
    game = Game.objects.get(slug="delta_force")
    assert game.name == "三角洲行动"
    assert game.is_active is True
    st = ServiceType.objects.get(code="account_rental")
    assert st.is_active is True
    offering = Offering.objects.get(game=game, service_type=st)
    assert offering.is_active is True


@pytest.mark.django_db
def test_list_games_returns_active_only(api_client: APIClient) -> None:
    call_command("loaddata", "delta_force")
    Game.objects.create(slug="inactive-game", name="Hidden", is_active=False)
    response = api_client.get(reverse("game-list"))
    assert response.status_code == status.HTTP_200_OK
    slugs = {row["slug"] for row in response.json()}
    assert "delta_force" in slugs
    assert "inactive-game" not in slugs


@pytest.mark.django_db
def test_list_service_types(api_client: APIClient) -> None:
    call_command("loaddata", "delta_force")
    response = api_client.get(reverse("service-type-list"))
    assert response.status_code == status.HTTP_200_OK
    codes = {row["code"] for row in response.json()}
    assert "account_rental" in codes


@pytest.mark.django_db
def test_list_active_offerings_includes_seed(api_client: APIClient) -> None:
    call_command("loaddata", "delta_force")
    response = api_client.get(reverse("offering-list"))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert len(body) >= 1
    row = body[0]
    assert row["game"]["slug"] == "delta_force"
    assert row["service_type"]["code"] == "account_rental"
    assert row["is_active"] is True


@pytest.mark.django_db
def test_inactive_offering_hidden_from_list(api_client: APIClient) -> None:
    call_command("loaddata", "delta_force")
    Offering.objects.all().update(is_active=False)
    response = api_client.get(reverse("offering-list"))
    assert response.status_code == status.HTTP_200_OK
    assert response.json() == []


@pytest.mark.django_db
def test_offering_unique_game_service_type() -> None:
    from django.db import IntegrityError, transaction

    game = Game.objects.create(slug="g1", name="G1")
    st = ServiceType.objects.create(code="account_rental", name="Account rental")
    Offering.objects.create(game=game, service_type=st)
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Offering.objects.create(game=game, service_type=st)
