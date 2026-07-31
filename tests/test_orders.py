"""Order place + buyer cancel (ticket 05)."""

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


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="seller_o", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="buyer_o", password="secure-pass-123")


@pytest.fixture
def active_listing(db, seller) -> Listing:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Rent me",
        description="desc",
        rent="15.00",
        deposit="30.00",
        rental_days=2,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


def _auth(client: APIClient, user) -> APIClient:
    client.force_authenticate(user=user)
    return client


@pytest.mark.django_db
def test_place_order_pending_snapshots(api_client, buyer, active_listing) -> None:
    _auth(api_client, buyer)
    response = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["status"] == Order.Status.PENDING
    assert body["rent"] == "15.00"
    assert body["deposit"] == "30.00"
    assert body["rental_days"] == 2
    assert body["buyer"] == buyer.id
    assert body["seller"] == active_listing.seller_id
    assert Order.objects.filter(listing=active_listing, status=Order.Status.PENDING).count() == 1


@pytest.mark.django_db
def test_exclusive_reservation_blocks_second_buyer(
    api_client, buyer, active_listing
) -> None:
    """Phase C: unexpired ListingReservation is exclusive per listing."""
    other = User.objects.create_user(username="buyer2", password="secure-pass-123")
    _auth(api_client, buyer)
    r1 = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    assert r1.status_code == status.HTTP_201_CREATED
    _auth(api_client, other)
    r2 = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    assert r2.status_code == status.HTTP_400_BAD_REQUEST
    assert Order.objects.filter(listing=active_listing, status=Order.Status.PENDING).count() == 1


@pytest.mark.django_db
def test_cannot_order_own_listing(api_client, seller, active_listing) -> None:
    _auth(api_client, seller)
    response = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_cannot_order_non_active_listing(api_client, buyer, seller) -> None:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    pending_listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Not live",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    _auth(api_client, buyer)
    response = api_client.post(
        reverse("order-list-create"),
        {"listing_id": pending_listing.id},
        format="json",
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_order_detail_participant_only(api_client, buyer, seller, active_listing) -> None:
    stranger = User.objects.create_user(username="stranger", password="secure-pass-123")
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    ).json()["id"]

    ok = api_client.get(reverse("order-detail", args=[order_id]))
    assert ok.status_code == status.HTTP_200_OK

    _auth(api_client, seller)
    assert api_client.get(reverse("order-detail", args=[order_id])).status_code == status.HTTP_200_OK

    _auth(api_client, stranger)
    assert api_client.get(reverse("order-detail", args=[order_id])).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_mine_as_buyer_and_seller(api_client, buyer, seller, active_listing) -> None:
    _auth(api_client, buyer)
    api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    mine_buyer = api_client.get(reverse("order-mine"), {"role": "buyer"})
    assert mine_buyer.status_code == status.HTTP_200_OK
    assert len(mine_buyer.json()) == 1

    _auth(api_client, seller)
    mine_seller = api_client.get(reverse("order-mine"), {"role": "seller"})
    assert len(mine_seller.json()) == 1

    mine_all = api_client.get(reverse("order-mine"))
    assert len(mine_all.json()) == 1


@pytest.mark.django_db
def test_buyer_cancel_pending(api_client, buyer, active_listing) -> None:
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    ).json()["id"]
    response = api_client.post(reverse("order-cancel", args=[order_id]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == Order.Status.CANCELLED


@pytest.mark.django_db
def test_seller_cannot_cancel_buyer_order(api_client, buyer, seller, active_listing) -> None:
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    ).json()["id"]
    _auth(api_client, seller)
    response = api_client.post(reverse("order-cancel", args=[order_id]))
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_place_requires_auth(api_client, active_listing) -> None:
    response = api_client.post(
        reverse("order-list-create"),
        {"listing_id": active_listing.id},
        format="json",
    )
    assert response.status_code in (
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    )
