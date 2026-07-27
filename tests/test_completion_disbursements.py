"""Complete rental creates deposit_refund + seller_payout (Phase B ticket 04)."""

from datetime import timedelta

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
from apps.payments.models import Disbursement
from apps.payments.services.disbursements import ensure_completion_disbursements

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


def _paid_order(api_client, rent="10.00", deposit="20.00") -> Order:
    seller = User.objects.create_user(
        username=f"cd_s_{User.objects.count()}", password="secure-pass-123"
    )
    buyer = User.objects.create_user(
        username=f"cd_b_{User.objects.count()}", password="secure-pass-123"
    )
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="CD",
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
def test_complete_creates_two_pending_disbursements(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)

    rows = list(Disbursement.objects.filter(order=order).order_by("type"))
    assert len(rows) == 2
    by_type = {d.type: d for d in rows}
    assert by_type[Disbursement.Type.DEPOSIT_REFUND].amount == order.deposit
    assert by_type[Disbursement.Type.DEPOSIT_REFUND].user_id == order.buyer_id
    assert by_type[Disbursement.Type.DEPOSIT_REFUND].status == (
        Disbursement.Status.PENDING_APPROVAL
    )
    assert by_type[Disbursement.Type.SELLER_PAYOUT].amount == order.rent
    assert by_type[Disbursement.Type.SELLER_PAYOUT].user_id == order.seller_id
    assert by_type[Disbursement.Type.SELLER_PAYOUT].status == (
        Disbursement.Status.PENDING_APPROVAL
    )


@pytest.mark.django_db
def test_completion_disbursements_idempotent(api_client) -> None:
    order = _paid_order(api_client)
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
        status=Order.Status.COMPLETED,
    )
    order.refresh_from_db()
    ensure_completion_disbursements(order=order)
    ensure_completion_disbursements(order=order)
    assert Disbursement.objects.filter(order=order).count() == 2


@pytest.mark.django_db
def test_skip_deposit_disbursement_when_zero(api_client) -> None:
    order = _paid_order(api_client, rent="10.00", deposit="0.00")
    Order.objects.filter(pk=order.pk).update(
        ends_at=timezone.now() - timedelta(seconds=1),
    )
    order.refresh_from_db()
    complete_order_if_due(order=order)
    types = set(Disbursement.objects.filter(order=order).values_list("type", flat=True))
    assert types == {Disbursement.Type.SELLER_PAYOUT}
