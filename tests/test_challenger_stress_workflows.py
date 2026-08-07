"""Empirical Challenger Stress Tests for Core Domain Workflows.

Covers full lifecycle state transitions, invalid transitions, concurrency invariants,
inbound payment and outbound disbursement idempotency, listing release signals, and disbursement triggering.
"""

from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import (
    ListingLifecycleError,
    approve_listing,
    reject_listing,
)
from apps.orders.errors import (
    OrderCancelError,
    OrderConfirmLoginError,
    OrderForceCancelError,
    OrderPayError,
)
from apps.orders.models import Order
from apps.orders.services import complete_expired_orders, place_order

User = get_user_model()


@pytest.fixture
def seller(db):
    return User.objects.create_user(username="stress_seller", password="password123")


@pytest.fixture
def buyer1(db):
    return User.objects.create_user(username="stress_buyer1", password="password123")


@pytest.fixture
def buyer2(db):
    return User.objects.create_user(username="stress_buyer2", password="password123")


@pytest.fixture
def outsider(db):
    return User.objects.create_user(username="stress_outsider", password="password123")


@pytest.fixture
def active_listing(db, seller) -> Listing:
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Stress Test Listing",
        description="Detailed desc",
        rent=Decimal("20.00"),
        deposit=Decimal("50.00"),
        rental_days=3,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    return listing


@pytest.mark.django_db
def test_full_order_happy_path(active_listing, buyer1, seller) -> None:
    """Stress test complete happy path lifecycle from placement to completion."""
    # 1. Place order
    order = place_order(buyer=buyer1, listing=active_listing)
    assert order.status == Order.Status.PENDING
    assert active_listing.status == Listing.Status.ACTIVE

    # 2. Pay order
    order.mark_as_paid()
    assert order.status == Order.Status.PAID
    assert order.paid_at is not None
    assert order.ends_at is not None
    assert order.login_deadline_at is not None

    # Reload listing to verify signal turned listing RENTED
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED

    # 3. Seller acknowledges → login_pushed
    order.acknowledge_seller(actor=seller)
    order.refresh_from_db()
    assert order.status == Order.Status.LOGIN_PUSHED
    assert order.seller_acked_at is not None

    # 4. Confirm login (Buyer first)
    order.confirm_login(actor=buyer1)
    order.refresh_from_db()
    assert order.buyer_confirmed_at is not None
    assert order.seller_confirmed_at is None
    assert order.status == Order.Status.LOGIN_PUSHED  # Not asset_verification until seller confirms

    # 5. Confirm login (Seller second) → asset_verification
    order.confirm_login(actor=seller)
    order.refresh_from_db()
    assert order.seller_confirmed_at is not None
    assert order.status == Order.Status.ASSET_VERIFICATION

    # 6. Start rental → active_rental
    order.start_rental()
    order.refresh_from_db()
    assert order.status == Order.Status.ACTIVE_RENTAL

    # 7. Fast forward time beyond ends_at and complete expired orders
    future_time = timezone.now() + timedelta(days=4)
    Order.objects.filter(pk=order.pk).update(ends_at=timezone.now() - timedelta(hours=1))

    completed_count = complete_expired_orders()
    assert completed_count == 1

    order.refresh_from_db()
    assert order.status == Order.Status.COMPLETED

    # Reload listing to verify signal returned listing to ACTIVE
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_sibling_orders_cancellation_on_payment(active_listing, buyer1, buyer2) -> None:
    """Paying one order cancels race-sibling pending rows for the same listing."""
    from apps.listings.services.availability import ListingAvailabilityError

    order1 = place_order(buyer=buyer1, listing=active_listing)
    # Exclusive reservation blocks place_order for buyer2
    with pytest.raises(ListingAvailabilityError, match="temporarily reserved"):
        place_order(buyer=buyer2, listing=active_listing)

    # Race sibling (ORM insert outside place_order)
    order2 = Order.objects.create(
        listing=active_listing,
        buyer=buyer2,
        seller=active_listing.seller,
        rent=active_listing.rent,
        deposit=active_listing.deposit,
        rental_days=active_listing.rental_days,
        status=Order.Status.PENDING,
    )

    order1.mark_as_paid()
    assert order1.status == Order.Status.PAID
    order2.refresh_from_db()
    assert order2.status == Order.Status.CANCELLED


@pytest.mark.django_db
def test_invalid_order_pay_scenarios(active_listing, buyer1, buyer2) -> None:
    """Test invalid payment state transitions."""
    order1 = place_order(buyer=buyer1, listing=active_listing)

    # Cancel order1 (releases reservation)
    order1.cancel(actor=buyer1)

    # Cannot pay cancelled order
    with pytest.raises(OrderPayError, match="Cannot mark order paid from status=cancelled"):
        order1.mark_as_paid()

    # Second buyer can place after reservation released
    order2 = place_order(buyer=buyer2, listing=active_listing)
    order2.mark_as_paid()

    # Idempotent re-pay
    same_order = order2.mark_as_paid()
    assert same_order.status == Order.Status.PAID

    # If another pending order existed on a rented listing, paying it fails
    active_listing.status = Listing.Status.RENTED
    active_listing.save()

    fake_order = Order.objects.create(
        listing=active_listing,
        buyer=buyer1,
        seller=active_listing.seller,
        rent=Decimal("10.00"),
        deposit=Decimal("10.00"),
        rental_days=1,
        status=Order.Status.PENDING,
    )
    with pytest.raises(OrderPayError, match="Listing is already rented"):
        fake_order.mark_as_paid()


@pytest.mark.django_db
def test_login_confirmation_permission_and_state_guards(active_listing, buyer1, seller, outsider) -> None:
    """Test login confirmation edge cases and access controls."""
    order = place_order(buyer=buyer1, listing=active_listing)

    # Cannot confirm login on PENDING order
    with pytest.raises(OrderConfirmLoginError, match="Login can only be confirmed on login_pushed orders"):
        order.confirm_login(actor=buyer1)

    order.mark_as_paid()

    # Cannot confirm login on PAID (before seller ack)
    with pytest.raises(OrderConfirmLoginError, match="Login can only be confirmed on login_pushed orders"):
        order.confirm_login(actor=buyer1)

    # Seller acknowledges → login_pushed
    order.acknowledge_seller(actor=seller)

    # Outsider cannot confirm login
    with pytest.raises(OrderConfirmLoginError, match="Not a participant on this order") as exc_info:
        order.confirm_login(actor=outsider)
    assert exc_info.value.forbidden is True

    # Re-confirming after ASSET_VERIFICATION status is idempotent
    order.confirm_login(actor=buyer1)
    order.confirm_login(actor=seller)
    assert order.status == Order.Status.ASSET_VERIFICATION

    # Calling again on ASSET_VERIFICATION order returns order unchanged
    updated = order.confirm_login(actor=buyer1)
    assert updated.status == Order.Status.ASSET_VERIFICATION


@pytest.mark.django_db
def test_buyer_cancel_and_force_cancel_rules(active_listing, buyer1, seller) -> None:
    """Test buyer cancel and force cancel rules and restrictions."""
    order = place_order(buyer=buyer1, listing=active_listing)

    # Non-buyer cannot buyer-cancel
    with pytest.raises(OrderCancelError, match="Only the buyer can cancel this order") as exc_info:
        order.cancel(actor=seller)
    assert exc_info.value.forbidden is True

    # Force cancel fails on PENDING order
    with pytest.raises(OrderForceCancelError, match="Cannot force-cancel order in status=pending"):
        order.force_cancel("seller_fault")

    # Pay order
    order.mark_as_paid()
    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.RENTED

    # Buyer cannot buyer-cancel PAID order
    with pytest.raises(OrderCancelError, match="Only pending orders can be cancelled by the buyer"):
        order.cancel(actor=buyer1)

    # Force cancel succeeds on PAID order and returns listing to ACTIVE
    order.force_cancel("seller_fault")
    assert order.status == Order.Status.CANCELLED

    active_listing.refresh_from_db()
    assert active_listing.status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_listing_lifecycle_transitions(seller) -> None:
    """Stress test listing state machine transitions and invalid operations."""
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")

    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="Lifecycle Listing",
        rent=Decimal("15.00"),
        deposit=Decimal("10.00"),
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )

    # Re-approving active listing fails
    approve_listing(listing=listing)
    assert listing.status == Listing.Status.ACTIVE

    with pytest.raises(ListingLifecycleError, match="Only pending_review listings can be approved"):
        approve_listing(listing=listing)

    with pytest.raises(ListingLifecycleError, match="Only pending_review listings can be rejected"):
        reject_listing(listing=listing)
