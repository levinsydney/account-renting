"""Complete rentals whose ends_at has passed."""

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.models import Order
from apps.payments.services.disbursements import ensure_completion_disbursements


def _free_listing_if_rented(listing: Listing) -> None:
    """Return listing to active when the holding rental ends (if still rented)."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.status == Listing.Status.RENTED:
        listing.status = Listing.Status.ACTIVE
        listing.save(update_fields=["status", "updated_at"])


def _finalize_completed_order(order: Order) -> None:
    _free_listing_if_rented(order.listing)
    ensure_completion_disbursements(order=order)


@transaction.atomic
def complete_order_if_due(*, order: Order) -> Order:
    """If paid/active and ends_at <= now, mark completed and free listing."""
    order = Order.objects.select_for_update().select_related("listing").get(pk=order.pk)
    if order.status not in (Order.Status.PAID, Order.Status.ACTIVE):
        return order
    if order.ends_at is None or order.ends_at > timezone.now():
        return order

    order.status = Order.Status.COMPLETED
    order.save(update_fields=["status", "updated_at"])
    _finalize_completed_order(order)
    return order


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
        order.status = Order.Status.COMPLETED
        order.save(update_fields=["status", "updated_at"])
        _finalize_completed_order(order)
        count += 1
    return count
