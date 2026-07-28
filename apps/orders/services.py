"""Unified Order services facade."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.errors import OrderValidationError
from apps.orders.models import Order


@transaction.atomic
def place_order(*, buyer: AbstractBaseUser, listing: Listing) -> Order:
    """Place a pending order on an active listing."""
    listing = Listing.objects.select_for_update().select_related("seller").get(pk=listing.pk)

    if listing.status != Listing.Status.ACTIVE:
        raise OrderValidationError("Listing is not available for order.", field="listing_id")
    if listing.seller_id == buyer.pk:
        raise OrderValidationError("You cannot order your own listing.", field="listing_id")

    return Order.objects.create(
        listing=listing,
        buyer=buyer,
        seller_id=listing.seller_id,
        rent=listing.rent,
        deposit=listing.deposit,
        rental_days=listing.rental_days,
        status=Order.Status.PENDING,
    )


@transaction.atomic
def complete_expired_orders() -> int:
    """Bulk-complete all due paid/active orders. Returns count completed."""
    now = timezone.now()
    due: QuerySet[Order] = Order.objects.filter(
        status__in=(Order.Status.PAID, Order.Status.ACTIVE),
        ends_at__lte=now,
    ).select_for_update()
    count = 0
    for order in due:
        order.complete()
        count += 1
    return count

