"""Unified Order services facade."""

from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.errors import OrderValidationError
from apps.orders.models import Order

_TWO_PLACES = Decimal("0.01")
_RESERVATION_MINUTES = 15
_MAX_ACTIVE_ORDERS = 2
_MAX_PENDING_ORDERS = 1

_ACTIVE_ORDER_STATUSES = (
    Order.Status.PAID,
    Order.Status.LOGIN_PUSHED,
    Order.Status.ASSET_VERIFICATION,
    Order.Status.ACTIVE_RENTAL,
)


@transaction.atomic
def place_order(*, buyer: AbstractBaseUser, listing: Listing) -> Order:
    """Place a pending order on an active listing.

    Enforces concurrency caps: max 2 active orders and max 1 pending order per buyer.
    Creates a 15-minute ListingReservation that is released on payment.
    """
    listing = (
        Listing.objects.select_for_update()
        .select_related("seller", "offering")
        .get(pk=listing.pk)
    )

    if listing.status != Listing.Status.ACTIVE:
        raise OrderValidationError("Listing is not available for order.", field="listing_id")
    if listing.seller_id == buyer.pk:
        raise OrderValidationError("You cannot order your own listing.", field="listing_id")

    # Concurrency cap: max 1 pending order per buyer
    pending_count = Order.objects.filter(
        buyer=buyer,
        status=Order.Status.PENDING,
    ).count()
    if pending_count >= _MAX_PENDING_ORDERS:
        raise OrderValidationError(
            "You already have a pending order. Pay or cancel it first.",
            field="listing_id",
        )

    # Concurrency cap: max 2 active orders per buyer
    active_count = Order.objects.filter(
        buyer=buyer,
        status__in=_ACTIVE_ORDER_STATUSES,
    ).count()
    if active_count >= _MAX_ACTIVE_ORDERS:
        raise OrderValidationError(
            "You have reached the maximum number of active orders.",
            field="listing_id",
        )

    # Sweep expired reservations for this buyer (check-on-read)
    from apps.listings.models import ListingReservation
    ListingReservation.objects.filter(
        buyer=buyer,
        expires_at__lt=timezone.now(),
    ).delete()

    offering = listing.offering
    commission_rate = offering.commission_rate
    handling_fee_rate = offering.handling_fee_rate
    commission_amount = (listing.rent * commission_rate).quantize(_TWO_PLACES)
    handling_fee_amount = (listing.rent * handling_fee_rate).quantize(_TWO_PLACES)

    order = Order.objects.create(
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

    ListingReservation.objects.create(
        listing=listing,
        buyer=buyer,
        expires_at=timezone.now() + timedelta(minutes=_RESERVATION_MINUTES),
    )

    return order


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

