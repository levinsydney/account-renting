"""Payment model + checkout + fake webhook (Phase B ticket 02)."""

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
from apps.payments.models import Payment

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="chk_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="chk_buyer", password="secure-pass-123")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="chk_buyer2", password="secure-pass-123")


@pytest.fixture
def pending_order(api_client, seller, buyer) -> Order:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Pay flow",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=2,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    return Order.objects.get(pk=order_id)


@pytest.mark.django_db
def test_create_payment_for_pending_order(api_client, buyer, pending_order) -> None:
    api_client.force_authenticate(user=buyer)
    response = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    )
    assert response.status_code == status.HTTP_201_CREATED
    body = response.json()
    assert body["status"] == Payment.Status.CREATED
    assert body["provider"] == "fake"
    assert body["amount"] == "30.50"  # rent(10) + handling_fee(0.50) + deposit(20)
    assert body["external_id"].startswith("fake_pay_")
    assert Payment.objects.filter(order=pending_order).count() == 1


@pytest.mark.django_db
def test_create_payment_reuses_open_created(api_client, buyer, pending_order) -> None:
    api_client.force_authenticate(user=buyer)
    url = reverse("order-payment-create", args=[pending_order.id])
    p1 = api_client.post(url).json()["id"]
    p2 = api_client.post(url).json()["id"]
    assert p1 == p2
    assert Payment.objects.filter(order=pending_order).count() == 1


@pytest.mark.django_db
def test_fake_webhook_marks_paid_and_rents_listing(
    api_client, buyer, pending_order
) -> None:
    api_client.force_authenticate(user=buyer)
    payment = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    ).json()

    api_client.logout()
    before = timezone.now()
    wh = api_client.post(
        reverse("payment-fake-webhook"),
        {"payment_id": payment["id"]},
        format="json",
    )
    after = timezone.now()
    assert wh.status_code == status.HTTP_200_OK
    assert wh.json()["status"] == Payment.Status.SUCCEEDED

    pending_order.refresh_from_db()
    assert pending_order.status == Order.Status.PAID
    assert pending_order.paid_at is not None
    assert pending_order.ends_at == pending_order.paid_at + timedelta(days=2)
    assert before <= pending_order.paid_at <= after
    assert Listing.objects.get(pk=pending_order.listing_id).status == Listing.Status.RENTED


@pytest.mark.django_db
def test_fake_webhook_rejected_when_gateway_not_fake(
    api_client, buyer, pending_order, settings
) -> None:
    """Fake success path must fail closed if PAYMENT_GATEWAY is not fake."""
    api_client.force_authenticate(user=buyer)
    payment = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    ).json()
    api_client.logout()

    settings.PAYMENT_GATEWAY = "wechat"
    wh = api_client.post(
        reverse("payment-fake-webhook"),
        {"payment_id": payment["id"]},
        format="json",
    )
    assert wh.status_code == status.HTTP_403_FORBIDDEN
    payment_row = Payment.objects.get(pk=payment["id"])
    assert payment_row.status == Payment.Status.CREATED
    pending_order.refresh_from_db()
    assert pending_order.status == Order.Status.PENDING


@pytest.mark.django_db
def test_webhook_idempotent(api_client, buyer, pending_order) -> None:
    api_client.force_authenticate(user=buyer)
    payment_id = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    ).json()["id"]
    url = reverse("payment-fake-webhook")
    r1 = api_client.post(url, {"payment_id": payment_id}, format="json")
    r2 = api_client.post(url, {"payment_id": payment_id}, format="json")
    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r2.json()["status"] == Payment.Status.SUCCEEDED
    assert Order.objects.filter(pk=pending_order.pk, status=Order.Status.PAID).count() == 1


@pytest.mark.django_db
def test_first_pay_wins_via_webhook(
    api_client, buyer, buyer2, seller, pending_order
) -> None:
    # Race sibling pending (bypass exclusive place_order hold)
    o2 = Order.objects.create(
        listing_id=pending_order.listing_id,
        buyer=buyer2,
        seller=seller,
        rent=pending_order.rent,
        deposit=pending_order.deposit,
        rental_days=pending_order.rental_days,
        status=Order.Status.PENDING,
    )

    api_client.force_authenticate(user=buyer)
    payment_id = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    ).json()["id"]
    api_client.post(
        reverse("payment-fake-webhook"),
        {"payment_id": payment_id},
        format="json",
    )

    assert Order.objects.get(pk=pending_order.pk).status == Order.Status.PAID
    o2.refresh_from_db()
    assert o2.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_legacy_pay_still_works(api_client, buyer, pending_order) -> None:
    api_client.force_authenticate(user=buyer)
    response = api_client.post(reverse("order-pay", args=[pending_order.id]))
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == Order.Status.PAID
    assert Payment.objects.filter(
        order=pending_order, status=Payment.Status.SUCCEEDED
    ).exists()


@pytest.mark.django_db
def test_seller_cannot_create_payment(api_client, seller, pending_order) -> None:
    api_client.force_authenticate(user=seller)
    response = api_client.post(
        reverse("order-payment-create", args=[pending_order.id]),
    )
    assert response.status_code == status.HTTP_403_FORBIDDEN
