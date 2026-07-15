"""Dual confirm-login → active (ticket 07)."""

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
    return User.objects.create_user(username="cl_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="cl_buyer", password="secure-pass-123")


@pytest.fixture
def paid_order(db, api_client, seller, buyer) -> Order:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="CL listing",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    return Order.objects.get(pk=order_id)


@pytest.mark.django_db
def test_one_sided_confirm_stays_paid(api_client, buyer, paid_order) -> None:
    api_client.force_authenticate(user=buyer)
    response = api_client.post(reverse("order-confirm-login", args=[paid_order.id]))
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["status"] == Order.Status.PAID
    assert body["buyer_confirmed_at"] is not None
    assert body["seller_confirmed_at"] is None


@pytest.mark.django_db
def test_both_confirms_become_active(api_client, buyer, seller, paid_order) -> None:
    api_client.force_authenticate(user=buyer)
    api_client.post(reverse("order-confirm-login", args=[paid_order.id]))
    api_client.force_authenticate(user=seller)
    response = api_client.post(reverse("order-confirm-login", args=[paid_order.id]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == Order.Status.ACTIVE
    paid_order.refresh_from_db()
    assert paid_order.buyer_confirmed_at is not None
    assert paid_order.seller_confirmed_at is not None


@pytest.mark.django_db
def test_confirm_idempotent_for_same_party(api_client, buyer, paid_order) -> None:
    api_client.force_authenticate(user=buyer)
    url = reverse("order-confirm-login", args=[paid_order.id])
    r1 = api_client.post(url)
    r2 = api_client.post(url)
    assert r1.status_code == status.HTTP_200_OK
    assert r2.status_code == status.HTTP_200_OK
    assert r1.json()["buyer_confirmed_at"] == r2.json()["buyer_confirmed_at"]
    assert r2.json()["status"] == Order.Status.PAID


@pytest.mark.django_db
def test_stranger_cannot_confirm(api_client, paid_order) -> None:
    stranger = User.objects.create_user(username="cl_stranger", password="secure-pass-123")
    api_client.force_authenticate(user=stranger)
    response = api_client.post(reverse("order-confirm-login", args=[paid_order.id]))
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_cannot_confirm_before_paid(api_client, buyer, seller) -> None:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Pending pay",
        description="",
        rent="5.00",
        deposit="5.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    response = api_client.post(reverse("order-confirm-login", args=[order_id]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
