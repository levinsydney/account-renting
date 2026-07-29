"""Unit tests for Order signals and decoupled receivers."""

from decimal import Decimal
from unittest.mock import MagicMock

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.orders.signals import order_cancelled, order_completed, order_force_cancelled, order_paid
from apps.payments.models import Disbursement, Payment
from apps.payments.services import create_order_payment, mark_payment_succeeded

User = get_user_model()


@pytest.fixture
def signal_buyer(db):
    return User.objects.create_user(username="sig_buyer", password="password")


@pytest.fixture
def signal_seller(db):
    return User.objects.create_user(username="sig_seller", password="password")


@pytest.fixture
def active_listing(signal_seller):
    game = Game.objects.create(slug="sig_game", name="Signal Game", is_active=True)
    st = ServiceType.objects.create(code="account_rental", name="Rental", is_active=True)
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=signal_seller,
        offering=offering,
        title="Sig Listing",
        rent=Decimal("50.00"),
        deposit=Decimal("20.00"),
        rental_days=2,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


@pytest.mark.django_db
def test_order_paid_signal_triggers_listing_rented_and_sibling_eviction(signal_buyer, signal_seller, active_listing):
    buyer2 = User.objects.create_user(username="sig_buyer2", password="password")
    
    o1 = Order.objects.create(
        listing=active_listing,
        buyer=signal_buyer,
        seller=signal_seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=2,
        status=Order.Status.PENDING,
    )
    o2 = Order.objects.create(
        listing=active_listing,
        buyer=buyer2,
        seller=signal_seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=2,
        status=Order.Status.PENDING,
    )

    paid_receiver = MagicMock()
    order_paid.connect(paid_receiver)

    try:
        o1.mark_as_paid()
        paid_receiver.assert_called_once()

        active_listing.refresh_from_db()
        assert active_listing.status == Listing.Status.RENTED

        o2.refresh_from_db()
        assert o2.status == Order.Status.CANCELLED
    finally:
        order_paid.disconnect(paid_receiver)


@pytest.mark.django_db
def test_order_completed_signal_triggers_listing_release_and_disbursements(signal_buyer, signal_seller, active_listing):
    order = Order.objects.create(
        listing=active_listing,
        buyer=signal_buyer,
        seller=signal_seller,
        rent=Decimal("50.00"),
        deposit=Decimal("20.00"),
        rental_days=2,
        status=Order.Status.PENDING,
    )
    payment = create_order_payment(order=order, buyer=signal_buyer)
    mark_payment_succeeded(payment=payment)

    order.refresh_from_db()
    order.ends_at = order.paid_at  # Force due
    order.save()

    completed_receiver = MagicMock()
    order_completed.connect(completed_receiver)

    try:
        order.complete()
        completed_receiver.assert_called_once()

        active_listing.refresh_from_db()
        assert active_listing.status == Listing.Status.ACTIVE

        disbursements = list(order.disbursements.all())
        assert len(disbursements) == 2
        types = {d.type for d in disbursements}
        assert types == {Disbursement.Type.DEPOSIT_REFUND, Disbursement.Type.SELLER_PAYOUT}
    finally:
        order_completed.disconnect(completed_receiver)


@pytest.mark.django_db
def test_order_force_cancelled_signal_triggers_full_refund(signal_buyer, signal_seller, active_listing):
    order = Order.objects.create(
        listing=active_listing,
        buyer=signal_buyer,
        seller=signal_seller,
        rent=Decimal("50.00"),
        deposit=Decimal("20.00"),
        rental_days=2,
        status=Order.Status.PENDING,
    )
    payment = create_order_payment(order=order, buyer=signal_buyer)
    mark_payment_succeeded(payment=payment)

    fc_receiver = MagicMock()
    order_force_cancelled.connect(fc_receiver)

    try:
        order.force_cancel("seller_fault")
        fc_receiver.assert_called_once()

        active_listing.refresh_from_db()
        assert active_listing.status == Listing.Status.ACTIVE

        disbursement = Disbursement.objects.get(order=order)
        assert disbursement.type == Disbursement.Type.FULL_REFUND
        assert disbursement.amount == Decimal("70.00")
    finally:
        order_force_cancelled.disconnect(fc_receiver)
