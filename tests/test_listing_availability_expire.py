"""Listing availability: expire hold (issue #5).

Seam: expire_hold + deadline enforce_expired_reservations adapter.
"""

from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing, ListingReservation
from apps.listings.services.availability import expire_hold
from apps.listings.services.lifecycle import approve_listing
from apps.orders.deadline_policy import enforce_expired_reservations
from apps.orders.models import Order
from apps.orders.services import place_order
from apps.orders.signals import order_cancelled

User = get_user_model()


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="ex_buyer", password="password")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="ex_buyer2", password="password")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="ex_seller", password="password")


@pytest.fixture
def active_listing(seller):
    game = Game.objects.create(slug="ex_game", name="Ex Game", is_active=True)
    st = ServiceType.objects.create(
        code="account_rental", name="Rental", is_active=True
    )
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Ex Listing",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


@pytest.mark.django_db
def test_expire_hold_cancels_pending_as_hold_expired(buyer, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    res = ListingReservation.objects.get(listing=active_listing, buyer=buyer)
    res.expires_at = timezone.now() - timedelta(minutes=1)
    res.save(update_fields=["expires_at"])

    receiver = MagicMock()
    order_cancelled.connect(receiver)
    try:
        n = expire_hold(reservation=res)
        assert n == 1
        receiver.assert_called()
        assert receiver.call_args.kwargs["source"] == Order.CancelSource.HOLD_EXPIRED
    finally:
        order_cancelled.disconnect(receiver)

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert not ListingReservation.objects.filter(pk=res.pk).exists()


@pytest.mark.django_db
def test_enforce_expired_reservations_uses_expire_hold(
    buyer, buyer2, seller, active_listing
):
    order = place_order(buyer=buyer, listing=active_listing)
    ListingReservation.objects.filter(listing=active_listing, buyer=buyer).update(
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    count = enforce_expired_reservations()
    assert count == 1
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    # Another buyer can place after timer expire
    place_order(buyer=buyer2, listing=active_listing)
    assert ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer2
    ).exists()


@pytest.mark.django_db
def test_claim_sweeps_expired_via_expire_hold(buyer, buyer2, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    ListingReservation.objects.filter(listing=active_listing, buyer=buyer).update(
        expires_at=timezone.now() - timedelta(minutes=1),
    )
    # place_order claim path should expire first buyer's hold+order
    place_order(buyer=buyer2, listing=active_listing)
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer2
    ).exists()
