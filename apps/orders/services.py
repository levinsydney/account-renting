"""Unified Order services facade."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.errors import OrderValidationError
from apps.orders.models import Order

_TWO_PLACES = Decimal("0.01")


@transaction.atomic
def place_order(*, buyer: AbstractBaseUser, listing: Listing) -> Order:
    """Place a pending order on an active listing."""
    listing = (
        Listing.objects.select_for_update()
        .select_related("seller", "offering")
        .get(pk=listing.pk)
    )

    if listing.status != Listing.Status.ACTIVE:
        raise OrderValidationError("Listing is not available for order.", field="listing_id")
    if listing.seller_id == buyer.pk:
        raise OrderValidationError("You cannot order your own listing.", field="listing_id")

    offering = listing.offering
    commission_rate = offering.commission_rate
    handling_fee_rate = offering.handling_fee_rate
    commission_amount = (listing.rent * commission_rate).quantize(_TWO_PLACES)
    handling_fee_amount = (listing.rent * handling_fee_rate).quantize(_TWO_PLACES)

    return Order.objects.create(
        listing=listing,
        buyer=buyer,
        seller_id=listing.seller_id,
        rent=listing.rent,
        deposit=listing.deposit,
        rental_days=listing.rental_days,
        commission_rate=commission_rate,
        commission_amount=commission_amount,
        handling_fee_rate=handling_fee_rate,
        handling_fee_amount=handling_fee_amount,
        status=Order.Status.PENDING,
    )


@transaction.atomic
def complete_expired_orders() -> int:
    """Bulk-complete all due paid/active orders. Returns count completed."""
    now = timezone.now()
    due: QuerySet[Order] = Order.objects.filter(
        status__in=(Order.Status.PAID, Order.Status.ACTIVE_RENTAL),
        ends_at__lte=now,
    ).select_for_update()
    count = 0
    for order in due:
        order.complete()
        count += 1
    return count

