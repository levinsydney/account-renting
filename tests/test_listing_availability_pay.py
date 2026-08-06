"""Listing availability: first-pay wins + return to market (issue #6).

Seam: assert_free_for_pay, on_paid, on_released; mark_as_paid integration.
"""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing, ListingReservation
from apps.listings.services.availability import (
    ListingAvailabilityError,
    assert_free_for_pay,
    on_paid,
    on_released,
)
from apps.listings.services.lifecycle import approve_listing
from apps.orders.errors import OrderPayError
from apps.orders.models import Order
from apps.orders.services import place_order
from apps.orders.signals import order_cancelled

User = get_user_model()


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="fp_buyer", password="password")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="fp_buyer2", password="password")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="fp_seller", password="password")


@pytest.fixture
def active_listing(seller):
    game = Game.objects.create(slug="fp_game", name="FP Game", is_active=True)
    st = ServiceType.objects.create(
        code="account_rental", name="Rental", is_active=True
    )
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="FP Listing",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


def _race_sibling(*, listing, buyer, seller) -> Order:
    """Pending inserted outside place_order (bypasses exclusive claim)."""
    return Order.objects.create(
        listing=listing,
        buyer=buyer,
        seller=seller,
        rent=listing.rent,
        deposit=listing.deposit,
        rental_days=listing.rental_days,
        status=Order.Status.PENDING,
    )


@pytest.mark.django_db
def test_assert_free_for_pay_ok_when_active(active_listing):
    assert_free_for_pay(listing=active_listing)


@pytest.mark.django_db
def test_assert_free_for_pay_fails_when_rented(active_listing):
    active_listing.status = Listing.Status.RENTED
    active_listing.save(update_fields=["status"])
    with pytest.raises(ListingAvailabilityError, match="rented|already"):
        assert_free_for_pay(listing=active_listing)


@pytest.mark.django_db
def test_on_paid_rents_supersedes_releases_hold(buyer, buyer2, seller, active_listing):
    order1 = place_order(buyer=buyer, listing=active_listing)
    order2 = _race_sibling(listing=active_listing, buyer=buyer2, seller=seller)

    receiver = MagicMock()
    order_cancelled.connect(receiver)
    try:
        on_paid(order=order1)
    finally:
        order_cancelled.disconnect(receiver)

    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED
    order2.refresh_from_db()
    assert order2.status == Order.Status.CANCELLED
    assert not ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer
    ).exists()
    # Superseded source on at least one cancel for sibling
    sources = [
        c.kwargs.get("source")
        for c in receiver.call_args_list
        if c.kwargs.get("order") and c.kwargs["order"].pk == order2.pk
    ]
    assert Order.CancelSource.SUPERSEDED in sources


@pytest.mark.django_db
def test_mark_as_paid_first_pay_wins(buyer, buyer2, seller, active_listing):
    order1 = place_order(buyer=buyer, listing=active_listing)
    order2 = _race_sibling(listing=active_listing, buyer=buyer2, seller=seller)

    order1.mark_as_paid()
    assert order1.status == Order.Status.PAID
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED
    order2.refresh_from_db()
    assert order2.status == Order.Status.CANCELLED

    with pytest.raises((OrderPayError, ListingAvailabilityError)):
        order2.mark_as_paid()


@pytest.mark.django_db
def test_on_released_returns_listing_active(buyer, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    order.mark_as_paid()
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED

    on_released(order=order)
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_complete_and_force_cancel_release_via_signal(buyer, seller, active_listing):
    from django.utils import timezone
    from datetime import timedelta

    order = place_order(buyer=buyer, listing=active_listing)
    order.mark_as_paid()
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(hours=1),
        status=Order.Status.ACTIVE_RENTAL,
    )
    order.refresh_from_db()
    order.complete()
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.ACTIVE

    # Force-cancel path on a second rental cycle
    order2 = place_order(buyer=buyer, listing=active_listing)
    order2.mark_as_paid()
    order2.force_cancel(Order.ForceCancelReason.PLATFORM_ERROR)
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.ACTIVE
