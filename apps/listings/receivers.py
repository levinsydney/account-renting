"""Signal receivers for listings app."""

from django.dispatch import receiver
from django.utils import timezone

from apps.listings.models import Listing
from apps.orders.signals import order_cancelled, order_completed, order_force_cancelled, order_paid


@receiver(order_paid)
def handle_order_paid(sender, order, **kwargs):
    """Mark listing rented and evict sibling pending orders."""
    from apps.orders.models import Order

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


@receiver([order_completed, order_force_cancelled])
def handle_order_released(sender, order, **kwargs):
    """Return listing to active when rental completes or is force-cancelled."""
    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.RENTED:
        listing.status = Listing.Status.ACTIVE
        listing.save(update_fields=["status", "updated_at"])
