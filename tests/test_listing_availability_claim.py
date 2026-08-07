"""Listing availability: exclusive hold claim + cancel release (issue #3).

Seam: apps.listings.services.availability claim / on_cancelled;
place_order orchestration.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing, ListingReservation
from apps.listings.services.availability import (
    ListingAvailabilityError,
    claim,
    on_cancelled,
)
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.orders.services import place_order

User = get_user_model()


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="av_buyer", password="password")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="av_buyer2", password="password")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="av_seller", password="password")


@pytest.fixture
def active_listing(seller):
    game = Game.objects.create(slug="av_game", name="AV Game", is_active=True)
    st = ServiceType.objects.create(
        code="account_rental", name="Rental", is_active=True
    )
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="AV Listing",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


@pytest.mark.django_db
def test_claim_creates_exclusive_reservation(buyer, active_listing):
    claim(listing=active_listing, buyer=buyer)
    res = ListingReservation.objects.get(listing=active_listing, buyer=buyer)
    assert res.expires_at > timezone.now()
    delta = res.expires_at - timezone.now()
    assert timedelta(minutes=14) < delta < timedelta(minutes=16)


@pytest.mark.django_db
def test_claim_rejects_when_unexpired_hold_exists(buyer, buyer2, active_listing):
    claim(listing=active_listing, buyer=buyer)
    with pytest.raises(ListingAvailabilityError, match="reserved"):
        claim(listing=active_listing, buyer=buyer2)
    assert ListingReservation.objects.filter(listing=active_listing).count() == 1


@pytest.mark.django_db
def test_on_cancelled_releases_reservation(buyer, seller, active_listing):
    claim(listing=active_listing, buyer=buyer)
    order = Order.objects.create(
        listing=active_listing,
        buyer=buyer,
        seller=seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=1,
        status=Order.Status.PENDING,
    )
    on_cancelled(order=order)
    assert not ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer
    ).exists()


@pytest.mark.django_db
def test_place_order_uses_claim_exclusive(buyer, buyer2, seller, active_listing):
    place_order(buyer=buyer, listing=active_listing)
    assert ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer
    ).exists()
    with pytest.raises(ListingAvailabilityError, match="reserved"):
        place_order(buyer=buyer2, listing=active_listing)


@pytest.mark.django_db
def test_buyer_cancel_releases_hold_via_signal(buyer, buyer2, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    assert ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer
    ).exists()
    order.cancel(buyer)
    assert not ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer
    ).exists()
    # Second buyer can now place
    place_order(buyer=buyer2, listing=active_listing)
    assert ListingReservation.objects.filter(
        listing=active_listing, buyer=buyer2
    ).exists()
