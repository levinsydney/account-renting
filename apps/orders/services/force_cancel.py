"""Manager force-cancel for paid/active orders."""

from django.db import transaction

from apps.listings.models import Listing
from apps.orders.models import Order
from apps.payments.services.disbursements import ensure_force_cancel_full_refund


class OrderForceCancelError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


@transaction.atomic
def force_cancel_order(*, order: Order) -> Order:
    """Cancel paid or active order, free listing, enqueue full_refund if charged."""
    order = Order.objects.select_for_update().select_related("listing").get(pk=order.pk)
    if order.status not in (Order.Status.PAID, Order.Status.ACTIVE):
        raise OrderForceCancelError(
            "Only paid or active orders can be force-cancelled."
        )

    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])

    if listing.status == Listing.Status.RENTED:
        listing.status = Listing.Status.ACTIVE
        listing.save(update_fields=["status", "updated_at"])

    ensure_force_cancel_full_refund(order=order)
    return order
