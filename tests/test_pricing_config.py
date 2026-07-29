"""Pricing config: Offering rates, Order snapshots, deposit bounds, pay total (Phase C ticket 01)."""

from datetime import timedelta
from decimal import Decimal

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
from apps.payments.models import Disbursement, Payment

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="pc_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="pc_buyer", password="secure-pass-123")


def _auth(client: APIClient, user) -> APIClient:
    client.force_authenticate(user=user)
    return client


def _make_listing(seller, offering, rent="10.00", deposit="20.00") -> Listing:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="PC",
        description="",
        rent=rent,
        deposit=deposit,
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


# ── Offering defaults ──────────────────────────────────────────────


@pytest.mark.django_db
def test_offering_has_default_rates(offering) -> None:
    assert offering.commission_rate == Decimal("0.0500")
    assert offering.handling_fee_rate == Decimal("0.0500")


# ── place_order snapshots ──────────────────────────────────────────


@pytest.mark.django_db
def test_place_order_snapshots_rates_and_amounts(
    api_client, buyer, seller, offering
) -> None:
    offering.commission_rate = Decimal("0.1000")
    offering.handling_fee_rate = Decimal("0.0800")
    offering.save()

    listing = _make_listing(seller, offering, rent="100.00", deposit="200.00")
    _auth(api_client, buyer)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    )
    assert resp.status_code == status.HTTP_201_CREATED
    order = Order.objects.get(pk=resp.json()["id"])

    assert order.commission_rate == Decimal("0.1000")
    assert order.handling_fee_rate == Decimal("0.0800")
    assert order.commission_amount == Decimal("10.00")    # 100 × 0.10
    assert order.handling_fee_amount == Decimal("8.00")   # 100 × 0.08


@pytest.mark.django_db
def test_place_order_with_default_rates(api_client, buyer, seller, offering) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    )
    order = Order.objects.get(pk=resp.json()["id"])
    assert order.commission_rate == Decimal("0.0500")
    assert order.handling_fee_rate == Decimal("0.0500")
    assert order.commission_amount == Decimal("0.50")    # 10 × 0.05
    assert order.handling_fee_amount == Decimal("0.50")  # 10 × 0.05


# ── pay_total includes handling fee ────────────────────────────────


@pytest.mark.django_db
def test_pay_total_includes_handling_fee(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    )
    assert resp.json()["pay_total"] == "30.50"  # 10 + 0.50 + 20


# ── rates invisible in API ─────────────────────────────────────────


@pytest.mark.django_db
def test_rates_not_exposed_in_api(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    body = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()
    assert "commission_rate" not in body
    assert "handling_fee_rate" not in body
    assert "commission_amount" not in body
    assert "handling_fee_amount" in body  # amount visible


# ── deposit bounds ─────────────────────────────────────────────────


@pytest.mark.django_db
def test_deposit_below_rent_rejected(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    resp = api_client.post(
        reverse("listing-list-create"),
        {
            "offering_id": offering.id,
            "title": "Bad deposit",
            "description": "",
            "rent": "10.00",
            "deposit": "5.00",
            "rental_days": 1,
        },
        format="json",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST
    assert "deposit" in resp.json()


@pytest.mark.django_db
def test_deposit_above_5x_rent_rejected(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    resp = api_client.post(
        reverse("listing-list-create"),
        {
            "offering_id": offering.id,
            "title": "Bad deposit",
            "description": "",
            "rent": "10.00",
            "deposit": "51.00",
            "rental_days": 1,
        },
        format="json",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST
    assert "deposit" in resp.json()


@pytest.mark.django_db
def test_deposit_equal_rent_accepted(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    resp = api_client.post(
        reverse("listing-list-create"),
        {
            "offering_id": offering.id,
            "title": "Equal deposit",
            "description": "",
            "rent": "10.00",
            "deposit": "10.00",
            "rental_days": 1,
        },
        format="json",
    )
    assert resp.status_code == status.HTTP_201_CREATED


@pytest.mark.django_db
def test_deposit_equal_5x_rent_accepted(api_client, seller, offering) -> None:
    _auth(api_client, seller)
    resp = api_client.post(
        reverse("listing-list-create"),
        {
            "offering_id": offering.id,
            "title": "Max deposit",
            "description": "",
            "rent": "10.00",
            "deposit": "50.00",
            "rental_days": 1,
        },
        format="json",
    )
    assert resp.status_code == status.HTTP_201_CREATED


# ── payment amount includes handling fee ───────────────────────────


@pytest.mark.django_db
def test_payment_amount_includes_handling_fee(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    resp = api_client.post(reverse("order-payment-create", args=[order_id]))
    assert resp.status_code == status.HTTP_201_CREATED
    assert resp.json()["amount"] == "30.50"  # 10 + 0.50 + 20


# ── seller payout deducts commission ───────────────────────────────


@pytest.mark.django_db
def test_seller_payout_deducts_commission(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))

    order = Order.objects.get(pk=order_id)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    order.complete()

    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    assert payout.amount == Decimal("9.50")  # 10 × (1 - 0.05)


# ── full refund includes handling fee ──────────────────────────────


@pytest.mark.django_db
def test_full_refund_includes_handling_fee(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering, rent="10.00", deposit="20.00")
    _auth(api_client, buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))

    order = Order.objects.get(pk=order_id)
    order.force_cancel("seller_fault")

    refund = Disbursement.objects.get(
        order=order, type=Disbursement.Type.FULL_REFUND
    )
    assert refund.amount == Decimal("30.50")  # 10 + 0.50 + 20
