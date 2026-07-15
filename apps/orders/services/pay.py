"""Mark order paid after successful payment (first-pay-wins side effects)."""

from datetime import timedelta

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
def apply_successful_payment_to_order(*, order: Order) -> Order:
    """Transition pending order → paid; rent listing; cancel sibling pendings.

    Idempotent if order is already paid/active/completed.
    """
    order = (
        Order.objects.select_for_update()
        .select_related("listing")
        .get(pk=order.pk)
    )
    if order.status in (
        Order.Status.PAID,
        Order.Status.ACTIVE,
        Order.Status.COMPLETED,
    ):
        return order
    if order.status != Order.Status.PENDING:
        raise OrderPayError(f"Cannot mark order paid from status={order.status}.")

    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.RENTED:
        raise OrderPayError("Listing is already rented.")
    if listing.status != Listing.Status.ACTIVE:
        raise OrderPayError("Listing is not available for payment.")

    now = timezone.now()
    order.status = Order.Status.PAID
    order.paid_at = now
    order.ends_at = now + timedelta(days=order.rental_days)
    order.save(update_fields=["status", "paid_at", "ends_at", "updated_at"])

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
