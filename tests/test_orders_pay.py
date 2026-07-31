"""Simulated pay + first-pay-wins (ticket 06)."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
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
    return User.objects.create_user(username="pay_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="pay_buyer", password="secure-pass-123")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="pay_buyer2", password="secure-pass-123")


@pytest.fixture
def active_listing(db, seller) -> Listing:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Pay listing",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=3,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


def _auth(client: APIClient, user) -> APIClient:
    client.force_authenticate(user=user)
    return client


def _place(client: APIClient, user, listing_id: int) -> int:
    _auth(client, user)
    return client.post(
        reverse("order-list-create"),
        {"listing_id": listing_id},
        format="json",
    ).json()["id"]


@pytest.mark.django_db
def test_pay_sets_paid_and_ends_at(api_client, buyer, active_listing) -> None:
    order_id = _place(api_client, buyer, active_listing.id)
    before = timezone.now()
    response = api_client.post(reverse("order-pay", args=[order_id]))
    after = timezone.now()
    assert response.status_code == status.HTTP_200_OK
    body = response.json()
    assert body["status"] == Order.Status.PAID
    assert body["pay_total"] == "30.50"  # rent(10) + handling_fee(0.50) + deposit(20)
    assert body["paid_at"] is not None
    order = Order.objects.get(pk=order_id)
    assert order.paid_at is not None
    assert order.ends_at == order.paid_at + timedelta(days=3)
    assert before <= order.paid_at <= after
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED


@pytest.mark.django_db
def test_pay_evicts_orm_sibling_pending(
    api_client, buyer, buyer2, active_listing
) -> None:
    """Race: second pending inserted outside place_order is cancelled on pay."""
    o1 = _place(api_client, buyer, active_listing.id)
    # Bypass exclusive reservation to simulate a concurrent race row
    o2 = Order.objects.create(
        listing=active_listing,
        buyer=buyer2,
        seller=active_listing.seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=active_listing.rental_days,
        status=Order.Status.PENDING,
    )

    _auth(api_client, buyer)
    r1 = api_client.post(reverse("order-pay", args=[o1]))
    assert r1.status_code == status.HTTP_200_OK

    o2.refresh_from_db()
    assert o2.status == Order.Status.CANCELLED

    _auth(api_client, buyer2)
    r2 = api_client.post(reverse("order-pay", args=[o2.id]))
    assert r2.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_second_buyer_pay_fails_when_listing_rented(
    api_client, buyer, buyer2, active_listing
) -> None:
    o1 = _place(api_client, buyer, active_listing.id)
    _auth(api_client, buyer)
    api_client.post(reverse("order-pay", args=[o1]))
    # Race row left pending after listing is rented
    o2 = Order.objects.create(
        listing=active_listing,
        buyer=buyer2,
        seller=active_listing.seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=active_listing.rental_days,
        status=Order.Status.PENDING,
    )
    _auth(api_client, buyer2)
    response = api_client.post(reverse("order-pay", args=[o2.id]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert Order.objects.get(pk=o2.id).status == Order.Status.PENDING


@pytest.mark.django_db
def test_seller_cannot_pay(api_client, buyer, seller, active_listing) -> None:
    order_id = _place(api_client, buyer, active_listing.id)
    _auth(api_client, seller)
    response = api_client.post(reverse("order-pay", args=[order_id]))
    assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_cannot_pay_twice(api_client, buyer, active_listing) -> None:
    order_id = _place(api_client, buyer, active_listing.id)
    _auth(api_client, buyer)
    assert api_client.post(reverse("order-pay", args=[order_id])).status_code == 200
    again = api_client.post(reverse("order-pay", args=[order_id]))
    assert again.status_code == status.HTTP_400_BAD_REQUEST
