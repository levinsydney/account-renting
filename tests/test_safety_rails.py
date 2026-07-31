"""Safety rails: ListingReservation + concurrency caps (Phase C ticket 06)."""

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
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="sr_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="sr_buyer", password="secure-pass-123")


def _make_listing(seller, offering, rent="10.00", deposit="20.00") -> Listing:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="SR",
        description="",
        rent=rent,
        deposit=deposit,
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


def _place(api_client, buyer, listing_id) -> dict:
    api_client.force_authenticate(user=buyer)
    return api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing_id},
        format="json",
    ).json()


# ── ListingReservation ─────────────────────────────────────────────


@pytest.mark.django_db
def test_place_order_creates_reservation(api_client, buyer, seller, offering) -> None:
    from apps.listings.models import ListingReservation

    listing = _make_listing(seller, offering)
    _place(api_client, buyer, listing.id)
    reservation = ListingReservation.objects.get(listing=listing, buyer=buyer)
    assert reservation.expires_at is not None
    # expires_at should be ~15 min from now
    delta = reservation.expires_at - timezone.now()
    assert timedelta(minutes=14) < delta < timedelta(minutes=16)


@pytest.mark.django_db
def test_mark_as_paid_releases_reservation(
    api_client, buyer, seller, offering
) -> None:
    from apps.listings.models import ListingReservation

    listing = _make_listing(seller, offering)
    _place(api_client, buyer, listing.id)
    assert ListingReservation.objects.filter(listing=listing, buyer=buyer).count() == 1

    order = Order.objects.get(listing=listing, buyer=buyer)
    api_client.post(reverse("order-pay", args=[order.id]))
    assert ListingReservation.objects.filter(listing=listing, buyer=buyer).count() == 0


@pytest.mark.django_db
def test_expired_reservations_cleaned_on_place(
    api_client, buyer, seller, offering
) -> None:
    """Expired reservations are swept (check-on-read) when buyer places a new order."""
    from apps.listings.models import ListingReservation

    listing1 = _make_listing(seller, offering)
    _place(api_client, buyer, listing1.id)
    # Expire the reservation manually
    ListingReservation.objects.filter(buyer=buyer).update(
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    # Cancel the pending order so the cap doesn't block
    order = Order.objects.get(listing=listing1, buyer=buyer)
    api_client.post(reverse("order-cancel", args=[order.id]))

    listing2 = _make_listing(seller, offering)
    _place(api_client, buyer, listing2.id)
    # Old expired reservation should be gone; only the new one exists
    assert ListingReservation.objects.filter(buyer=buyer).count() == 1
    assert ListingReservation.objects.filter(buyer=buyer).first().listing_id == listing2.id


# ── Concurrency caps: pending ──────────────────────────────────────


@pytest.mark.django_db
def test_cannot_place_second_pending_order(
    api_client, buyer, seller, offering
) -> None:
    listing = _make_listing(seller, offering)
    r1 = _place(api_client, buyer, listing.id)
    assert r1["status"] == Order.Status.PENDING

    # Try to place another pending order
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_unexpired_reservation_blocks_other_buyer(
    api_client, buyer, seller, offering
) -> None:
    """Exclusive hold: second buyer cannot place while first reservation is live."""
    other = User.objects.create_user(username="sr_buyer2", password="secure-pass-123")
    listing = _make_listing(seller, offering)
    _place(api_client, buyer, listing.id)
    api_client.force_authenticate(user=other)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_expired_reservation_allows_other_buyer(
    api_client, buyer, seller, offering
) -> None:
    """After reservation expires (and pending is cleared), another buyer can order."""
    from apps.listings.models import ListingReservation

    other = User.objects.create_user(username="sr_buyer2", password="secure-pass-123")
    listing = _make_listing(seller, offering)
    _place(api_client, buyer, listing.id)
    ListingReservation.objects.filter(listing=listing, buyer=buyer).update(
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    # Cancel first buyer's pending so pending-cap doesn't matter; exclusivity is reservation
    order = Order.objects.get(listing=listing, buyer=buyer)
    api_client.force_authenticate(user=buyer)
    api_client.post(reverse("order-cancel", args=[order.id]))
    r2 = _place(api_client, other, listing.id)
    assert r2["status"] == Order.Status.PENDING


@pytest.mark.django_db
def test_buyer_cancel_releases_reservation(
    api_client, buyer, seller, offering
) -> None:
    from apps.listings.models import ListingReservation

    listing = _make_listing(seller, offering)
    body = _place(api_client, buyer, listing.id)
    assert ListingReservation.objects.filter(listing=listing, buyer=buyer).exists()
    api_client.force_authenticate(user=buyer)
    api_client.post(reverse("order-cancel", args=[body["id"]]))
    assert not ListingReservation.objects.filter(listing=listing, buyer=buyer).exists()


# ── Concurrency caps: active ───────────────────────────────────────


@pytest.mark.django_db
def test_cannot_exceed_two_active_orders(
    api_client, buyer, seller, offering
) -> None:
    listing1 = _make_listing(seller, offering)
    listing2 = _make_listing(seller, offering)
    listing3 = _make_listing(seller, offering)

    # Place and pay two orders
    o1 = _place(api_client, buyer, listing1.id)
    api_client.post(reverse("order-pay", args=[o1["id"]]))
    o2 = _place(api_client, buyer, listing2.id)
    api_client.post(reverse("order-pay", args=[o2["id"]]))

    # Third order should be rejected (2 active cap)
    api_client.force_authenticate(user=buyer)
    resp = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing3.id},
        format="json",
    )
    assert resp.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_can_place_when_under_active_cap(
    api_client, buyer, seller, offering
) -> None:
    listing1 = _make_listing(seller, offering)
    listing2 = _make_listing(seller, offering)

    # One active order
    o1 = _place(api_client, buyer, listing1.id)
    api_client.post(reverse("order-pay", args=[o1["id"]]))

    # Should be able to place another (1 active < 2 cap)
    r2 = _place(api_client, buyer, listing2.id)
    assert r2["status"] == Order.Status.PENDING


@pytest.mark.django_db
def test_completed_orders_dont_count_toward_cap(
    api_client, buyer, seller, offering
) -> None:
    from datetime import timedelta

    listing1 = _make_listing(seller, offering)
    listing2 = _make_listing(seller, offering)
    listing3 = _make_listing(seller, offering)

    # Two paid orders
    o1 = _place(api_client, buyer, listing1.id)
    api_client.post(reverse("order-pay", args=[o1["id"]]))
    o2 = _place(api_client, buyer, listing2.id)
    api_client.post(reverse("order-pay", args=[o2["id"]]))

    # Complete one
    Order.objects.filter(pk=o1["id"]).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    Order.objects.get(pk=o1["id"]).complete()

    # Now only 1 active — should be able to place a new order
    r3 = _place(api_client, buyer, listing3.id)
    assert r3["status"] == Order.Status.PENDING


@pytest.mark.django_db
def test_cancelled_pending_allows_new_order(
    api_client, buyer, seller, offering
) -> None:
    listing1 = _make_listing(seller, offering)
    listing2 = _make_listing(seller, offering)

    # Place and cancel
    o1 = _place(api_client, buyer, listing1.id)
    api_client.post(reverse("order-cancel", args=[o1["id"]]))

    # Should be able to place another (pending was cancelled)
    r2 = _place(api_client, buyer, listing2.id)
    assert r2["status"] == Order.Status.PENDING
