"""Order system cancels + order_cancelled source (issue #2).

Seam: Order.cancel / cancel_superseded / cancel_hold_expired.
"""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.errors import OrderCancelError
from apps.orders.models import Order
from apps.orders.signals import order_cancelled

User = get_user_model()


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="sys_buyer", password="password")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="sys_seller", password="password")


@pytest.fixture
def active_listing(seller):
    game = Game.objects.create(slug="sys_game", name="Sys Game", is_active=True)
    st = ServiceType.objects.create(
        code="account_rental", name="Rental", is_active=True
    )
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Sys Listing",
        rent=Decimal("50.00"),
        deposit=Decimal("20.00"),
        rental_days=2,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


def _pending_order(*, listing, buyer, seller) -> Order:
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
def test_buyer_cancel_emits_source_buyer(buyer, seller, active_listing):
    order = _pending_order(listing=active_listing, buyer=buyer, seller=seller)
    receiver = MagicMock()
    order_cancelled.connect(receiver)
    try:
        order.cancel(buyer)
        receiver.assert_called_once()
        kwargs = receiver.call_args.kwargs
        assert kwargs["order"].pk == order.pk
        assert kwargs["source"] == Order.CancelSource.BUYER
    finally:
        order_cancelled.disconnect(receiver)

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_cancel_superseded_pending_emits_source(buyer, seller, active_listing):
    order = _pending_order(listing=active_listing, buyer=buyer, seller=seller)
    receiver = MagicMock()
    order_cancelled.connect(receiver)
    try:
        result = order.cancel_superseded()
        assert result.status == Order.Status.CANCELLED
        receiver.assert_called_once()
        assert receiver.call_args.kwargs["source"] == Order.CancelSource.SUPERSEDED
    finally:
        order_cancelled.disconnect(receiver)

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert order.force_cancel_reason == ""


@pytest.mark.django_db
def test_cancel_hold_expired_pending_emits_source(buyer, seller, active_listing):
    order = _pending_order(listing=active_listing, buyer=buyer, seller=seller)
    receiver = MagicMock()
    order_cancelled.connect(receiver)
    try:
        result = order.cancel_hold_expired()
        assert result.status == Order.Status.CANCELLED
        receiver.assert_called_once()
        assert receiver.call_args.kwargs["source"] == Order.CancelSource.HOLD_EXPIRED
    finally:
        order_cancelled.disconnect(receiver)

    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    assert order.force_cancel_reason == ""


@pytest.mark.django_db
def test_cancel_superseded_rejects_non_pending(buyer, seller, active_listing):
    order = _pending_order(listing=active_listing, buyer=buyer, seller=seller)
    order.status = Order.Status.PAID
    order.save(update_fields=["status"])
    with pytest.raises(OrderCancelError):
        order.cancel_superseded()
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


@pytest.mark.django_db
def test_cancel_hold_expired_rejects_non_pending(buyer, seller, active_listing):
    order = _pending_order(listing=active_listing, buyer=buyer, seller=seller)
    order.status = Order.Status.PAID
    order.save(update_fields=["status"])
    with pytest.raises(OrderCancelError):
        order.cancel_hold_expired()
    order.refresh_from_db()
    assert order.status == Order.Status.PAID
