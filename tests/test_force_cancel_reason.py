"""Force-cancel reason enum + cancellation_payout_to_seller (Phase C ticket 03)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.errors import OrderForceCancelError
from apps.orders.models import Order
from apps.payments.models import Disbursement
from apps.payments.services.outbound_disbursement import execute
from apps.users.services.wallet import get_or_create_profile

User = get_user_model()


@pytest.fixture
def api_client() -> APIClient:
    return APIClient()


@pytest.fixture
def offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.get(service_type__code="account_rental")


def _paid_order(api_client, offering, rent="10.00", deposit="20.00") -> Order:
    seller = User.objects.create_user(
        username=f"fc3_s_{User.objects.count()}", password="secure-pass-123"
    )
    buyer = User.objects.create_user(
        username=f"fc3_b_{User.objects.count()}", password="secure-pass-123"
    )
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="FC3",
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


# ── Reason validation ──────────────────────────────────────────────


@pytest.mark.django_db
def test_other_reason_rejected(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    with pytest.raises(OrderForceCancelError, match="not allowed"):
        order.force_cancel("other")


@pytest.mark.django_db
def test_invalid_reason_rejected(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    with pytest.raises(OrderForceCancelError, match="Invalid"):
        order.force_cancel("not_a_real_reason")


@pytest.mark.django_db
def test_force_cancel_stores_reason(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("seller_fault")
    order.refresh_from_db()
    assert order.force_cancel_reason == "seller_fault"


# ── buyer_fault → cancellation_payout_to_seller ────────────────────


@pytest.mark.django_db
def test_buyer_fault_creates_cancellation_payout(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("buyer_fault")
    d = Disbursement.objects.get(
        order=order, type=Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER
    )
    expected = (order.rent * (Decimal("1") - order.commission_rate)) + order.deposit
    assert d.amount == expected.quantize(Decimal("0.01"))
    assert d.user_id == order.seller_id
    assert d.status == Disbursement.Status.PENDING_APPROVAL


@pytest.mark.django_db
def test_buyer_fault_no_full_refund(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("buyer_fault")
    assert not Disbursement.objects.filter(
        order=order, type=Disbursement.Type.FULL_REFUND
    ).exists()


# ── Full-refund reasons ────────────────────────────────────────────


@pytest.mark.parametrize("reason", ["seller_fault", "mutual_agree", "platform_error", "safety_fraud"])
@pytest.mark.django_db
def test_full_refund_reasons_create_full_refund(api_client, offering, reason) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel(reason)
    d = Disbursement.objects.get(order=order, type=Disbursement.Type.FULL_REFUND)
    assert d.amount == order.rent + order.handling_fee_amount + order.deposit
    assert d.user_id == order.buyer_id


# ── Cancellation payout execution ──────────────────────────────────


@pytest.mark.django_db
def test_execute_cancellation_payout_credits_seller(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("buyer_fault")
    d = Disbursement.objects.get(
        order=order, type=Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER
    )
    execute(disbursement=d)
    d.refresh_from_db()
    assert d.status == Disbursement.Status.EXECUTED
    expected = (order.rent * (Decimal("1") - order.commission_rate)) + order.deposit
    assert get_or_create_profile(user=order.seller).balance == expected.quantize(
        Decimal("0.01")
    )


# ── report_asset_mismatch uses seller_fault money path ─────────────


@pytest.mark.django_db
def test_report_mismatch_creates_full_refund(api_client, offering) -> None:
    """report_asset_mismatch fires order_force_cancelled with seller_fault."""
    order = _paid_order(api_client, offering)
    order.acknowledge_seller(order.seller)
    order.confirm_login(order.buyer)
    order.confirm_login(order.seller)
    order.report_asset_mismatch(order.buyer)

    d = Disbursement.objects.get(order=order, type=Disbursement.Type.FULL_REFUND)
    assert d.amount == order.rent + order.handling_fee_amount + order.deposit
    assert d.user_id == order.buyer_id


# ── Idempotency ────────────────────────────────────────────────────


@pytest.mark.django_db
def test_force_cancel_disbursements_idempotent(api_client, offering) -> None:
    from apps.orders.disbursement_recipes import DisbursementRecipe
    from apps.payments.services.outbound_disbursement import on_order_force_cancelled

    order = _paid_order(api_client, offering)
    order.force_cancel("buyer_fault")
    on_order_force_cancelled(
        order=order, recipe=DisbursementRecipe.CANCELLATION_PAYOUT_TO_SELLER.value
    )
    on_order_force_cancelled(
        order=order, recipe=DisbursementRecipe.CANCELLATION_PAYOUT_TO_SELLER.value
    )
    assert (
        Disbursement.objects.filter(
            order=order, type=Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER
        ).count()
        == 1
    )


# ── safety_fraud flags both parties ────────────────────────────────


@pytest.mark.django_db
def test_safety_fraud_flags_both_parties(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("safety_fraud")
    buyer_profile = get_or_create_profile(user=order.buyer)
    seller_profile = get_or_create_profile(user=order.seller)
    assert buyer_profile.is_flagged is True
    assert seller_profile.is_flagged is True


@pytest.mark.django_db
def test_non_safety_reasons_do_not_flag(api_client, offering) -> None:
    order = _paid_order(api_client, offering)
    order.force_cancel("seller_fault")
    buyer_profile = get_or_create_profile(user=order.buyer)
    seller_profile = get_or_create_profile(user=order.seller)
    assert buyer_profile.is_flagged is False
    assert seller_profile.is_flagged is False
