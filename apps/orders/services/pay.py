"""Simulated payment: first pay wins on a listing."""

from datetime import timedelta

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.models import Order


class OrderPayError(Exception):
    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        self.message = message
        self.forbidden = forbidden
        super().__init__(message)


@transaction.atomic
def simulate_pay(*, order: Order, actor: AbstractBaseUser) -> Order:
    """Mark order paid (no gateway). First successful pay rents the listing.

    ends_at = paid_at + rental_days (each day = 24 hours via timedelta).
    Sibling pending orders on the same listing are cancelled.
    """
    order = (
        Order.objects.select_for_update()
        .select_related("listing")
        .get(pk=order.pk)
    )
    listing = Listing.objects.select_for_update().get(pk=order.listing_id)

    if order.buyer_id != actor.pk:
        raise OrderPayError("Only the buyer can pay for this order.", forbidden=True)
    if order.status != Order.Status.PENDING:
        raise OrderPayError("Only pending orders can be paid.")
    if listing.status == Listing.Status.RENTED:
        raise OrderPayError("Listing is already rented.")
    if listing.status != Listing.Status.ACTIVE:
        raise OrderPayError("Listing is not available for payment.")

    now = timezone.now()
    order.status = Order.Status.PAID
    order.paid_at = now
    order.ends_at = now + timedelta(days=order.rental_days)
    order.save(
        update_fields=["status", "paid_at", "ends_at", "updated_at"],
    )

    listing.status = Listing.Status.RENTED
    listing.save(update_fields=["status", "updated_at"])

    Order.objects.filter(
        listing_id=listing.pk,
        status=Order.Status.PENDING,
    ).exclude(pk=order.pk).update(
        status=Order.Status.CANCELLED,
        updated_at=now,
    )

    return order
