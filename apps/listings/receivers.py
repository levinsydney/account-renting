"""Signal receivers for listings app — thin adapters into Listing availability."""

from django.dispatch import receiver

from apps.orders.signals import (
    order_cancelled,
    order_completed,
    order_force_cancelled,
    order_paid,
)


@receiver(order_paid)
def handle_order_paid(sender, order, **kwargs):
    from apps.listings.services.availability import on_paid

    on_paid(order=order)


@receiver(order_cancelled)
def handle_order_cancelled_release_reservation(sender, order, **kwargs):
    from apps.listings.services.availability import on_cancelled

    on_cancelled(order=order)


@receiver([order_completed, order_force_cancelled])
def handle_order_released(sender, order, **kwargs):
    from apps.listings.services.availability import on_released

    on_released(order=order)
