"""Signal receivers for listings app."""

from django.dispatch import receiver
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.signals import (
    order_cancelled,
    order_completed,
    order_force_cancelled,
    order_paid,
)


@receiver(order_paid)
def handle_order_paid(sender, order, **kwargs):
    """Mark listing rented, evict sibling pending orders, release reservation."""
    from apps.orders.models import Order
    from apps.listings.models import ListingReservation

    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.ACTIVE:
        listing.status = Listing.Status.RENTED
        listing.save(update_fields=["status", "updated_at"])

    now = timezone.now()
    Order.objects.filter(
        listing_id=listing.pk,
        status=Order.Status.PENDING,
    ).exclude(pk=order.pk).update(
        status=Order.Status.CANCELLED,
        updated_at=now,
    )

    # Release the buyer's reservation on this listing
    ListingReservation.objects.filter(
        listing=listing,
        buyer_id=order.buyer_id,
    ).delete()


@receiver(order_cancelled)
def handle_order_cancelled_release_reservation(sender, order, **kwargs):
    """Release listing reservation when buyer cancels a pending order."""
    from apps.listings.models import ListingReservation

    ListingReservation.objects.filter(
        listing_id=order.listing_id,
        buyer_id=order.buyer_id,
    ).delete()


@receiver([order_completed, order_force_cancelled])
def handle_order_released(sender, order, **kwargs):
    """Return listing to active when rental completes or is force-cancelled."""
    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.RENTED:
        listing.status = Listing.Status.ACTIVE
        listing.save(update_fields=["status", "updated_at"])
