"""Refunded terminal state (Phase C ticket 04)."""

from datetime import timedelta
from decimal import Decimal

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
from apps.payments.models import Disbursement
from apps.payments.services.execute_disbursement import approve_and_execute_disbursement
from apps.users.services.wallet import get_or_create_profile

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


def _paid_order(api_client, offering) -> Order:
    seller = User.objects.create_user(
        username=f"rf_s_{User.objects.count()}", password="secure-pass-123"
    )
    buyer = User.objects.create_user(
        username=f"rf_b_{User.objects.count()}", password="secure-pass-123"
    )
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="RF",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    api_client.force_authenticate(user=buyer)
    order_id = api_client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    api_client.post(reverse("order-pay", args=[order_id]))
    return Order.objects.get(pk=order_id)


def _completed_order(api_client, offering) -> Order:
    order = _paid_order(api_client, offering)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    order.complete()
    return order


# ── mark_refunded basics ───────────────────────────────────────────


@pytest.mark.django_db
def test_mark_refunded_from_completed(api_client, offering) -> None:
    order = _completed_order(api_client, offering)
    order.mark_refunded()
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED
    assert order.refunded_at is not None


@pytest.mark.django_db
def test_mark_refunded_from_cancelled(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("seller_fault")
    order.mark_refunded()
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED


@pytest.mark.django_db
def test_mark_refunded_idempotent(api_client, offering) -> None:
    order = _completed_order(api_client, offering)
    order.mark_refunded()
    refunded_at = order.refunded_at
    order.mark_refunded()
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED
    assert order.refunded_at == refunded_at


@pytest.mark.django_db
def test_mark_refunded_rejects_active_status(api_client, offering) -> None:
    from apps.orders.errors import OrderTransitionError

    order = _paid_order(api_client, offering)
    with pytest.raises(OrderTransitionError, match="Cannot mark order refunded"):
        order.mark_refunded()


# ── disbursement_executed signal → auto-refund ─────────────────────


@pytest.mark.django_db
def test_executing_deposit_refund_triggers_refunded(api_client, offering) -> None:
    """Completed order: deposit_refund (buyer-bound) executed → refunded."""
    order = _completed_order(api_client, offering)
    deposit_refund = Disbursement.objects.get(
        order=order, type=Disbursement.Type.DEPOSIT_REFUND
    )
    approve_and_execute_disbursement(disbursement=deposit_refund)
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED


@pytest.mark.django_db
def test_executing_seller_payout_does_not_trigger_refunded(
    api_client, offering
) -> None:
    """Seller payout is seller-bound; executing it alone should NOT refund."""
    order = _completed_order(api_client, offering)
    seller_payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    approve_and_execute_disbursement(disbursement=seller_payout)
    order.refresh_from_db()
    assert order.status == Order.Status.COMPLETED  # Still completed


@pytest.mark.django_db
def test_refunded_not_blocked_by_unexecuted_seller_payout(
    api_client, offering
) -> None:
    """deposit_refund executed → refunded, even if seller_payout is still pending."""
    order = _completed_order(api_client, offering)
    deposit_refund = Disbursement.objects.get(
        order=order, type=Disbursement.Type.DEPOSIT_REFUND
    )
    approve_and_execute_disbursement(disbursement=deposit_refund)
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED
    # seller_payout still pending
    seller_payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    assert seller_payout.status == Disbursement.Status.PENDING_APPROVAL


@pytest.mark.django_db
def test_executing_full_refund_triggers_refunded(api_client, offering) -> None:
    """Force-cancelled (seller_fault): full_refund executed → refunded."""
    order = _paid_order(api_client, offering)
    order.force_cancel("seller_fault")
    full_refund = Disbursement.objects.get(
        order=order, type=Disbursement.Type.FULL_REFUND
    )
    approve_and_execute_disbursement(disbursement=full_refund)
    order.refresh_from_db()
    assert order.status == Order.Status.REFUNDED


@pytest.mark.django_db
def test_buyer_fault_no_refund_transition(api_client, offering) -> None:
    """Force-cancelled (buyer_fault): no buyer-bound disbursements → stays cancelled."""
    order = _paid_order(api_client, offering)
    order.force_cancel("buyer_fault")
    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER
    )
    approve_and_execute_disbursement(disbursement=payout)
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED  # Not refunded
