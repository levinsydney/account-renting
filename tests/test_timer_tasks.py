"""Celery active timer tasks (Phase C ticket 05).

Tasks are called directly as functions — they're synchronous wrappers
around model methods. Mock timezone.now() for deadline boundary tests.
"""

from datetime import timedelta
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.orders.tasks import (
    process_asset_verification_expiry,
    process_auto_confirms,
    process_login_deadlines,
    process_seller_ack_deadlines,
)
from apps.payments.models import Disbursement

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
    return User.objects.create_user(username="tmr_seller", password="secure-pass-123")


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="tmr_buyer", password="secure-pass-123")


def _make_listing(seller, offering) -> Listing:
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="TMR",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


def _paid_order(api_client, buyer, seller, offering) -> Order:
    listing = _make_listing(seller, offering)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    return Order.objects.get(pk=order_id)


def _login_pushed_order(api_client, buyer, seller, offering) -> Order:
    order = _paid_order(api_client, buyer, seller, offering)
    order.acknowledge_seller(seller)
    return order


def _asset_verification_order(api_client, buyer, seller, offering) -> Order:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(buyer)
    order.confirm_login(seller)
    return order


# ── process_seller_ack_deadlines ───────────────────────────────────


@pytest.mark.django_db
def test_seller_ack_deadline_cancels_overdue(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    # Fast-forward paid_at by 31 minutes
    Order.objects.filter(pk=order.pk).update(
        paid_at=timezone.now() - timedelta(minutes=31),
    )
    count = process_seller_ack_deadlines()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert order.force_cancel_reason == "seller_fault"
    # Full refund should be created
    assert Disbursement.objects.filter(
        order=order, type=Disbursement.Type.FULL_REFUND
    ).exists()


@pytest.mark.django_db
def test_seller_ack_deadline_flags_seller(
    api_client, buyer, seller, offering
) -> None:
    """Seller no-show (ack timeout) must flag the seller profile."""
    from apps.users.models import UserProfile

    order = _paid_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        paid_at=timezone.now() - timedelta(minutes=31),
    )
    process_seller_ack_deadlines()
    profile, _ = UserProfile.objects.get_or_create(user=seller)
    assert profile.is_flagged is True
    buyer_profile, _ = UserProfile.objects.get_or_create(user=buyer)
    assert buyer_profile.is_flagged is False

@pytest.mark.django_db
def test_seller_ack_deadline_skips_recent(api_client, buyer, seller, offering) -> None:
    order = _paid_order(api_client, buyer, seller, offering)
    # Only 10 minutes since payment — not overdue
    Order.objects.filter(pk=order.pk).update(
        paid_at=timezone.now() - timedelta(minutes=10),
    )
    count = process_seller_ack_deadlines()
    assert count == 0
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


@pytest.mark.django_db
def test_seller_ack_deadline_skips_acked(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        paid_at=timezone.now() - timedelta(minutes=31),
    )
    count = process_seller_ack_deadlines()
    assert count == 0
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED


# ── process_login_deadlines ────────────────────────────────────────


@pytest.mark.django_db
def test_login_deadline_cancels_overdue(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    # Fast-forward login_deadline_at
    Order.objects.filter(pk=order.pk).update(
        login_deadline_at=timezone.now() - timedelta(minutes=1),
    )
    count = process_login_deadlines()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert order.force_cancel_reason == "mutual_agree"


@pytest.mark.django_db
def test_login_deadline_skips_not_overdue(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    # login_deadline_at is still in the future
    Order.objects.filter(pk=order.pk).update(
        login_deadline_at=timezone.now() + timedelta(minutes=30),
    )
    count = process_login_deadlines()
    assert count == 0
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED


# ── process_auto_confirms ──────────────────────────────────────────


@pytest.mark.django_db
def test_auto_confirm_after_15min_buyer_first(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(buyer)
    # Only buyer confirmed; fast-forward 16 min
    Order.objects.filter(pk=order.pk).update(
        buyer_confirmed_at=timezone.now() - timedelta(minutes=16),
    )
    count = process_auto_confirms()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.ASSET_VERIFICATION
    assert order.seller_confirmed_at is not None


@pytest.mark.django_db
def test_auto_confirm_after_15min_seller_first(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(seller)
    # Only seller confirmed; fast-forward 16 min
    Order.objects.filter(pk=order.pk).update(
        seller_confirmed_at=timezone.now() - timedelta(minutes=16),
    )
    count = process_auto_confirms()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.ASSET_VERIFICATION
    assert order.buyer_confirmed_at is not None


@pytest.mark.django_db
def test_auto_confirm_skips_recent(api_client, buyer, seller, offering) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    order.confirm_login(buyer)
    # Only 5 minutes since confirm — not overdue
    Order.objects.filter(pk=order.pk).update(
        buyer_confirmed_at=timezone.now() - timedelta(minutes=5),
    )
    count = process_auto_confirms()
    assert count == 0
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED


@pytest.mark.django_db
def test_auto_confirm_skips_no_confirms(
    api_client, buyer, seller, offering
) -> None:
    order = _login_pushed_order(api_client, buyer, seller, offering)
    # No one confirmed
    count = process_auto_confirms()
    assert count == 0
    assert order.status == Order.Status.LOGIN_PUSHED


# ── process_asset_verification_expiry ──────────────────────────────


@pytest.mark.django_db
def test_asset_verification_expiry_starts_rental(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    # Fast-forward verification start by 11 min
    Order.objects.filter(pk=order.pk).update(
        asset_verification_started_at=timezone.now() - timedelta(minutes=11),
    )
    count = process_asset_verification_expiry()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.ACTIVE_RENTAL


@pytest.mark.django_db
def test_asset_verification_expiry_skips_recent(
    api_client, buyer, seller, offering
) -> None:
    order = _asset_verification_order(api_client, buyer, seller, offering)
    # Only 5 minutes since verification started — not overdue
    Order.objects.filter(pk=order.pk).update(
        asset_verification_started_at=timezone.now() - timedelta(minutes=5),
    )
    count = process_asset_verification_expiry()
    assert count == 0
    order.refresh_from_db()
    assert order.status == Order.Status.ASSET_VERIFICATION


# ── select_for_update must run inside transaction.atomic ───────────


@pytest.mark.django_db
def test_timer_tasks_open_atomic_block(
    api_client, buyer, seller, offering
) -> None:
    """Each timer task must enter transaction.atomic before select_for_update."""
    from django.db import transaction
    from unittest.mock import patch

    order = _paid_order(api_client, buyer, seller, offering)
    Order.objects.filter(pk=order.pk).update(
        paid_at=timezone.now() - timedelta(minutes=31),
    )
    with patch(
        "apps.orders.deadline_policy.transaction.atomic",
        wraps=transaction.atomic,
    ) as mock_atomic:
        process_seller_ack_deadlines()
        assert mock_atomic.called


# ── process_expired_reservations (payment timeout) ─────────────────


@pytest.mark.django_db
def test_expired_reservation_cancels_pending_order(
    api_client, buyer, seller, offering
) -> None:
    from apps.listings.models import ListingReservation
    from apps.orders.tasks import process_expired_reservations

    listing = _make_listing(seller, offering)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    ListingReservation.objects.filter(listing=listing, buyer=buyer).update(
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    count = process_expired_reservations()
    assert count == 1
    order = Order.objects.get(pk=order_id)
    assert order.status == Order.Status.CANCELLED
    assert not ListingReservation.objects.filter(listing=listing, buyer=buyer).exists()


@pytest.mark.django_db
def test_unexpired_reservation_not_cancelled(
    api_client, buyer, seller, offering
) -> None:
    from apps.orders.tasks import process_expired_reservations

    listing = _make_listing(seller, offering)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    count = process_expired_reservations()
    assert count == 0
    assert Order.objects.get(pk=order_id).status == Order.Status.PENDING
