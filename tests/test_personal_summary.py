"""Personal summary API (ticket 09) — not under /dashboard/."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.mark.django_db
def test_personal_summary_requires_auth(api_client) -> None:
    response = api_client.get(reverse("personal-summary"))
    assert response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    )


@pytest.mark.django_db
def test_personal_summary_counts(api_client) -> None:
    seller = User.objects.create_user(username="ps_seller", password="secure-pass-123")
    buyer = User.objects.create_user(username="ps_buyer", password="secure-pass-123")
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")

    active = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Active one",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=active)
    Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Still pending",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )

    api_client.force_authenticate(user=buyer)
    api_client.post(
        reverse("order-list-create"),
        {"listing_id": active.id},
        format="json",
    )

    api_client.force_authenticate(user=seller)
    response = api_client.get(reverse("personal-summary"))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["active_listings_count"] == 1
    assert body["open_orders_as_buyer"] == 0
    assert body["open_orders_as_seller"] == 1
    assert body["balance"] == "0.00"

    api_client.force_authenticate(user=buyer)
    buyer_summary = api_client.get(reverse("personal-summary")).json()
    assert buyer_summary["active_listings_count"] == 0
    assert buyer_summary["open_orders_as_buyer"] == 1
    assert buyer_summary["open_orders_as_seller"] == 0


@pytest.mark.django_db
def test_path_is_personal_not_dashboard() -> None:
    url = reverse("personal-summary")
    assert url == "/api/v1/personal/summary/"
    assert "dashboard" not in url
