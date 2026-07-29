"""Disbursement model + UserProfile.balance (Phase B ticket 03)."""

from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse
from rest_framework.test import APIClient

from apps.catalog.models import Offering
from apps.listings.models import Listing
from apps.listings.services.lifecycle import approve_listing
from apps.orders.models import Order
from apps.payments.models import Disbursement, Payment
from apps.users.models import UserProfile
from apps.users.services.wallet import credit_balance, get_or_create_profile

User = get_user_model()


@pytest.fixture
def users(db):
    seller = User.objects.create_user(username="d_seller", password="secure-pass-123")
    buyer = User.objects.create_user(username="d_buyer", password="secure-pass-123")
    return seller, buyer


@pytest.fixture
def order_with_payment(db, users) -> tuple[Order, Payment]:
    seller, buyer = users
    call_command("loaddata", "delta_force")
    offering = Offering.objects.get(service_type__code="account_rental")
    listing = Listing.objects.create(
        seller=seller,
        offering=offering,
        title="D list",
        description="",
        rent="10.00",
        deposit="20.00",
        rental_days=1,
        status=Listing.Status.PENDING_REVIEW,
    )
    approve_listing(listing=listing)
    client = APIClient()
    client.force_authenticate(user=buyer)
    order_id = client.post(
        reverse("order-list-create"),
        {"listing_id": listing.id},
        format="json",
    ).json()["id"]
    client.post(reverse("order-pay", args=[order_id]))
    order = Order.objects.get(pk=order_id)
    payment = Payment.objects.filter(order=order, status=Payment.Status.SUCCEEDED).get()
    return order, payment


@pytest.mark.django_db
def test_profile_created_on_user_create(users) -> None:
    seller, buyer = users
    assert UserProfile.objects.filter(user=seller).exists()
    assert get_or_create_profile(user=buyer).balance == Decimal("0.00")


@pytest.mark.django_db
def test_balance_non_negative_constraint(users) -> None:
    seller, _ = users
    profile = get_or_create_profile(user=seller)
    profile.balance = Decimal("-1.00")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            profile.save()


@pytest.mark.django_db
def test_credit_balance(users) -> None:
    seller, _ = users
    credit_balance(user=seller, amount=Decimal("15.50"))
    assert get_or_create_profile(user=seller).balance == Decimal("15.50")


@pytest.mark.django_db
def test_disbursement_create_pending(order_with_payment) -> None:
    order, payment = order_with_payment
    d = Disbursement.objects.create(
        order=order,
        payment=payment,
        user=order.buyer,
        type=Disbursement.Type.DEPOSIT_REFUND,
        amount=order.deposit,
        status=Disbursement.Status.PENDING_APPROVAL,
    )
    assert d.status == Disbursement.Status.PENDING_APPROVAL
    assert Disbursement.objects.filter(status=Disbursement.Status.PENDING_APPROVAL).count() == 1


@pytest.mark.django_db
def test_disbursement_amount_must_be_positive(order_with_payment) -> None:
    order, payment = order_with_payment
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Disbursement.objects.create(
                order=order,
                payment=payment,
                user=order.buyer,
                type=Disbursement.Type.FULL_REFUND,
                amount=Decimal("0"),
            )


@pytest.mark.django_db
def test_disbursement_types_cover_phase_b() -> None:
    codes = {c.value for c in Disbursement.Type}
    assert codes == {
        "deposit_refund",
        "seller_payout",
        "full_refund",
        "cancellation_payout_to_seller",
    }
