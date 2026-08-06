"""Listing availability: hold claim/release (and later rent/expire).

See CONTEXT.md Listing availability; ADR 0016.
"""

from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.listings.models import Listing, ListingReservation
from apps.orders.deadline_policy import compute_reservation_expires_at
from common.errors import DomainError


class ListingAvailabilityError(DomainError):
    """Listing is not free to claim or pay."""


@transaction.atomic
def claim(*, listing: Listing, buyer: AbstractBaseUser) -> ListingReservation:
    """Exclusive hold for buyer on listing (after optional expired sweep).

    Caller must already hold a lock on ``listing`` when used from place_order.
    """
    from apps.orders.models import Order

    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    now = timezone.now()

    # Sweep expired holds on this listing (check-on-read).
    expired = ListingReservation.objects.filter(
        listing=listing,
        expires_at__lt=now,
    )
    for reservation in expired:
        for pending in Order.objects.filter(
            listing_id=reservation.listing_id,
            buyer_id=reservation.buyer_id,
            status=Order.Status.PENDING,
        ):
            pending.cancel_hold_expired()
        ListingReservation.objects.filter(pk=reservation.pk).delete()

    if ListingReservation.objects.filter(
        listing=listing,
        expires_at__gte=now,
    ).exists():
        raise ListingAvailabilityError(
            "This listing is temporarily reserved. Try again later.",
            field="listing_id",
        )

    return ListingReservation.objects.create(
        listing=listing,
        buyer=buyer,
        expires_at=compute_reservation_expires_at(now=now),
    )


def on_cancelled(*, order) -> None:
    """Release the buyer's reservation when a pending Order is cancelled."""
    ListingReservation.objects.filter(
        listing_id=order.listing_id,
        buyer_id=order.buyer_id,
    ).delete()
