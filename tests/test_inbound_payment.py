"""Inbound payment (money-in) — issue #7.

Seam: mark_payment_succeeded / inbound_payment module.
"""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from apps.catalog.models import Game, Offering, ServiceType
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.orders.services import place_order
from apps.payments.models import Payment
from apps.payments.services.checkout import create_order_payment
from apps.payments.services.inbound_payment import (
    InboundPaymentError,
    mark_payment_succeeded,
)

User = get_user_model()


@pytest.fixture
def buyer(db):
    return User.objects.create_user(username="cap_buyer", password="password")


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="cap_seller", password="password")


@pytest.fixture
def active_listing(seller):
    game = Game.objects.create(slug="cap_game", name="Cap Game", is_active=True)
    st = ServiceType.objects.create(
        code="account_rental", name="Rental", is_active=True
    )
    offering = Offering.objects.create(game=game, service_type=st, is_active=True)
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Cap Listing",
        rent=Decimal("10.00"),
        deposit=Decimal("20.00"),
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    return approve_listing(listing=listing)


@pytest.mark.django_db
def test_capture_succeeds_marks_payment_and_order_paid(buyer, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    payment = create_order_payment(order=order, buyer=buyer)
    payment = mark_payment_succeeded(payment=payment)
    assert payment.status == Payment.Status.SUCCEEDED
    order.refresh_from_db()
    assert order.status == Order.Status.PAID
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED


@pytest.mark.django_db
def test_capture_idempotent_second_call(buyer, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    payment = create_order_payment(order=order, buyer=buyer)
    p1 = mark_payment_succeeded(payment=payment)
    p2 = mark_payment_succeeded(payment=payment)
    assert p1.status == p2.status == Payment.Status.SUCCEEDED
    assert Order.objects.get(pk=order.pk).status == Order.Status.PAID


@pytest.mark.django_db
def test_capture_idempotent_when_listing_already_rented(buyer, seller, active_listing):
    """Second capture after happy path is no-op even though Listing is rented."""
    order = place_order(buyer=buyer, listing=active_listing)
    payment = create_order_payment(order=order, buyer=buyer)
    mark_payment_succeeded(payment=payment)
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED

    again = mark_payment_succeeded(payment=payment)
    assert again.status == Payment.Status.SUCCEEDED
    order.refresh_from_db()
    assert order.status == Order.Status.PAID


@pytest.mark.django_db
def test_capture_recovers_order_when_payment_already_succeeded(
    buyer, seller, active_listing
):
    """SUCCEEDED Payment + still-pending Order: recovery mark_as_paid while free."""
    order = place_order(buyer=buyer, listing=active_listing)
    payment = create_order_payment(order=order, buyer=buyer)
    payment.status = Payment.Status.SUCCEEDED
    payment.save(update_fields=["status", "updated_at"])
    assert order.status == Order.Status.PENDING

    payment = mark_payment_succeeded(payment=payment)
    assert payment.status == Payment.Status.SUCCEEDED
    order.refresh_from_db()
    assert order.status == Order.Status.PAID
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED


@pytest.mark.django_db
def test_capture_fails_when_listing_already_rented(buyer, seller, active_listing):
    order1 = place_order(buyer=buyer, listing=active_listing)
    p1 = create_order_payment(order=order1, buyer=buyer)
    mark_payment_succeeded(payment=p1)

    buyer2 = User.objects.create_user(username="cap_buyer2", password="password")
    # Race sibling pending without claim
    order2 = Order.objects.create(
        listing=active_listing,
        buyer=buyer2,
        seller=seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=1,
        status=Order.Status.PENDING,
    )
    p2 = Payment.objects.create(
        order=order2,
        provider="fake",
        amount=order2.rent + order2.deposit,
        currency="CNY",
        status=Payment.Status.CREATED,
        external_id="fake_race_cap",
        client_payload={},
    )
    with pytest.raises(InboundPaymentError, match="(?i)rent|active|free|avail"):
        mark_payment_succeeded(payment=p2)
    p2.refresh_from_db()
    assert p2.status == Payment.Status.FAILED
    assert p2.order.status == Order.Status.PENDING


@pytest.mark.django_db
def test_capture_cannot_succeed_failed_payment(buyer, seller, active_listing):
    order = place_order(buyer=buyer, listing=active_listing)
    payment = create_order_payment(order=order, buyer=buyer)
    payment.status = Payment.Status.FAILED
    payment.save(update_fields=["status"])
    with pytest.raises(InboundPaymentError, match="failed"):
        mark_payment_succeeded(payment=payment)


@pytest.mark.django_db
def test_no_settle_module():
    import importlib.util

    assert importlib.util.find_spec("apps.payments.services.settle") is None
    assert importlib.util.find_spec("apps.payments.services.payment_capture") is None
    assert importlib.util.find_spec("apps.payments.services.settlement") is None
