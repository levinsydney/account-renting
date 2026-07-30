"""Phase D ticket 03 — games-for-hall + publish-schema APIs."""

import pytest
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Offering


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def rental_offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    o = Offering.objects.select_related("game", "service_type").get(
        game__slug="delta_force",
        service_type__code="account_rental",
    )
    o.service_type.listing_schema = [
        {"key": "hav_coin", "label": "哈夫币", "type": "integer", "required": True, "min": 0},
    ]
    o.service_type.save()
    return o


@pytest.mark.django_db
def test_games_filtered_by_service_type(api_client, rental_offering) -> None:
    r = api_client.get(reverse("game-list"), {"service_type": "account_rental"})
    assert r.status_code == status.HTTP_200_OK
    ids = {row["id"] for row in r.json()}
    assert rental_offering.game_id in ids

    rental_offering.is_active = False
    rental_offering.save()
    r2 = api_client.get(reverse("game-list"), {"service_type": "account_rental"})
    ids2 = {row["id"] for row in r2.json()}
    assert rental_offering.game_id not in ids2


@pytest.mark.django_db
def test_publish_schema_returns_effective_fields(api_client, rental_offering) -> None:
    r = api_client.get(
        reverse("publish-schema"),
        {"game_id": rental_offering.game_id, "service_type": "account_rental"},
    )
    assert r.status_code == status.HTTP_200_OK
    body = r.json()
    assert body["game_id"] == rental_offering.game_id
    assert body["service_type"] == "account_rental"
    keys = [f["key"] for f in body["fields"]]
    assert "hav_coin" in keys


@pytest.mark.django_db
def test_publish_schema_404_when_inactive(api_client, rental_offering) -> None:
    rental_offering.is_active = False
    rental_offering.save()
    r = api_client.get(
        reverse("publish-schema"),
        {"game_id": rental_offering.game_id, "service_type": "account_rental"},
    )
    assert r.status_code == status.HTTP_404_NOT_FOUND
