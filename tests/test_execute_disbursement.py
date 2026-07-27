"""Approve/execute Disbursements (Phase B ticket 06)."""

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
from apps.orders.services.complete import complete_order_if_due
from apps.orders.services.force_cancel import force_cancel_order
from apps.payments.models import Disbursement
from apps.payments.services.execute_disbursement import (
    DisbursementError,
    approve_and_execute_disbursement,
    reject_disbursement,
)
from apps.users.services.wallet import get_or_create_profile

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


def _paid_order(api_client, rent="10.00", deposit="20.00") -> Order:
    seller = User.objects.create_user(
        username=f"ex_s_{User.objects.count()}", password="secure-pass-123"
    )
    buyer = User.objects.create_user(
        username=f"ex_b_{User.objects.count()}", password="secure-pass-123"
    )
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="EX",
        description="",
        rent=rent,
        deposit=deposit,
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


@pytest.mark.django_db
def test_execute_seller_payout_credits_balance(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    approve_and_execute_disbursement(disbursement=payout)
    payout.refresh_from_db()
    assert payout.status == Disbursement.Status.EXECUTED
    assert payout.executed_at is not None
    assert get_or_create_profile(user=order.seller).balance == order.rent


@pytest.mark.django_db
def test_execute_deposit_refund_via_gateway(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    refund = Disbursement.objects.get(
        order=order, type=Disbursement.Type.DEPOSIT_REFUND
    )
    approve_and_execute_disbursement(disbursement=refund)
    refund.refresh_from_db()
    assert refund.status == Disbursement.Status.EXECUTED
    assert refund.external_refund_id.startswith("fake_rf_")


@pytest.mark.django_db
def test_execute_full_refund_after_force_cancel(api_client) -> None:
    order = _paid_order(api_client)
    force_cancel_order(order=order)
    full = Disbursement.objects.get(order=order, type=Disbursement.Type.FULL_REFUND)
    approve_and_execute_disbursement(disbursement=full)
    full.refresh_from_db()
    assert full.status == Disbursement.Status.EXECUTED
    assert full.amount == order.rent + order.deposit


@pytest.mark.django_db
def test_reject_pending_disbursement(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    reject_disbursement(disbursement=payout, reason="dispute")
    payout.refresh_from_db()
    assert payout.status == Disbursement.Status.REJECTED
    assert payout.rejection_reason == "dispute"
    assert get_or_create_profile(user=order.seller).balance == Decimal("0.00")


@pytest.mark.django_db
def test_execute_idempotent(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    approve_and_execute_disbursement(disbursement=payout)
    approve_and_execute_disbursement(disbursement=payout)
    assert get_or_create_profile(user=order.seller).balance == order.rent


@pytest.mark.django_db
def test_cannot_reject_executed(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    payout = Disbursement.objects.get(
        order=order, type=Disbursement.Type.SELLER_PAYOUT
    )
    approve_and_execute_disbursement(disbursement=payout)
    with pytest.raises(DisbursementError):
        reject_disbursement(disbursement=payout)
