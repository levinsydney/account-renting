"""Force-cancel creates full_refund Disbursement (Phase B ticket 05)."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.payments.models import Disbursement

from apps.orders.disbursement_recipes import DisbursementRecipe
from apps.payments.services.outbound_disbursement import on_order_force_cancelled

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


def _paid_order(api_client) -> Order:
    seller = User.objects.create_user(
        username=f"fc_s_{User.objects.count()}", password="secure-pass-123"
    )
    buyer = User.objects.create_user(
        username=f"fc_b_{User.objects.count()}", password="secure-pass-123"
    )
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="FC",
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


@pytest.mark.django_db
def test_force_cancel_creates_full_refund(api_client) -> None:
    order = _paid_order(api_client)
    order.force_cancel("seller_fault")
    order.refresh_from_db()
    assert order.status == Order.Status.CANCELLED
    d = Disbursement.objects.get(order=order, type=Disbursement.Type.FULL_REFUND)
    assert d.amount == order.rent + order.handling_fee_amount + order.deposit
    assert d.user_id == order.buyer_id
    assert d.status == Disbursement.Status.PENDING_APPROVAL
    assert Listing.objects.get(pk=order.listing_id).status == Listing.Status.ACTIVE


@pytest.mark.django_db
def test_force_cancel_full_refund_idempotent(api_client) -> None:
    order = _paid_order(api_client)
    order.force_cancel("seller_fault")
    on_order_force_cancelled(
        order=order, recipe=DisbursementRecipe.FULL_REFUND_TO_BUYER.value
    )
    assert (
        Disbursement.objects.filter(
            order=order, type=Disbursement.Type.FULL_REFUND
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_no_disbursement_without_successful_payment(api_client) -> None:
    """Cancelled without charge → no full_refund row."""
    seller = User.objects.create_user(username="fc_np_s", password="secure-pass-123")
    buyer = User.objects.create_user(username="fc_np_b", password="secure-pass-123")
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="unpaid",
        description="",
        rent="10.00",
        deposit="10.00",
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
    order = Order.objects.get(pk=order_id)
    # Simulate never-paid cancelled path: set cancelled without force-cancel service
    Order.objects.filter(pk=order.pk).update(status=Order.Status.CANCELLED)
    order.refresh_from_db()
    result = on_order_force_cancelled(
        order=order, recipe=DisbursementRecipe.FULL_REFUND_TO_BUYER.value
    )
    assert result is None
    assert not Disbursement.objects.filter(order=order).exists()
