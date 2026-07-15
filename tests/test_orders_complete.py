"""Complete on ends_at + Manager force-cancel (ticket 08)."""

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
from apps.orders.services.complete import complete_expired_orders, complete_order_if_due
from apps.orders.services.force_cancel import force_cancel_order

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="comp_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="comp_buyer", password="secure-pass-123")


def _paid_order(api_client, seller, buyer, rental_days: int = 1) -> Order:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Complete me",
        description="",
        rent="10.00",
        deposit="10.00",
        rental_days=rental_days,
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
def test_complete_when_ends_at_passed(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    completed = complete_order_if_due(order=order)
    assert completed.status == Order.Status.COMPLETED
    listing = Listing.objects.get(pk=order.listing_id)
    assert listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_complete_on_detail_read(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(hours=1),
    )
    api_client.force_authenticate(user=buyer)
    response = api_client.get(reverse("order-detail", args=[order.pk]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == Order.Status.COMPLETED
    assert Listing.objects.get(pk=order.listing_id).status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_management_command_completes_expired(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(minutes=5),
    )
    call_command("complete_expired_orders")
    order.refresh_from_db()
    assert order.status == Order.Status.COMPLETED
    assert complete_expired_orders() == 0


@pytest.mark.django_db
def test_force_cancel_frees_listing(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    assert order.listing.status == Listing.Status.RENTED or (
        Listing.objects.get(pk=order.listing_id).status == Listing.Status.RENTED
    )
    force_cancel_order(order=order)
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert Listing.objects.get(pk=order.listing_id).status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_buyer_cannot_cancel_after_paid(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    api_client.force_authenticate(user=buyer)
    response = api_client.post(reverse("order-cancel", args=[order.pk]))
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


@pytest.mark.django_db
def test_complete_not_before_ends_at(api_client, seller, buyer) -> None:
    order = _paid_order(api_client, seller, buyer)
    order = complete_order_if_due(order=order)
    assert order.status == Order.Status.PAID
