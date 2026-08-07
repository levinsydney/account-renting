"""Listing availability: claim, expire hold, assert free for pay, on_paid/cancelled/released.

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
def expire_hold(*, reservation: ListingReservation) -> int:
    """Cancel pending Orders for this hold as hold_expired and delete the reservation.

    Returns the number of pending Orders cancelled.
    """
    from apps.orders.models import Order

    reservation = ListingReservation.objects.select_for_update().filter(
        pk=reservation.pk
    ).first()
    if reservation is None:
        return 0

    cancelled = 0
    pendings = Order.objects.filter(
        listing_id=reservation.listing_id,
        buyer_id=reservation.buyer_id,
        status=Order.Status.PENDING,
    )
    for order in pendings:
        order.cancel_hold_expired()
        cancelled += 1

    ListingReservation.objects.filter(pk=reservation.pk).delete()
    return cancelled


@transaction.atomic
def claim(*, listing: Listing, buyer: AbstractBaseUser) -> ListingReservation:
    """Exclusive hold for buyer on listing (after optional expired sweep).

    Caller must already hold a lock on ``listing`` when used from place_order.
    """
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    now = timezone.now()

    # Sweep expired holds on this listing (check-on-read) via expire_hold.
    expired = list(
        ListingReservation.objects.filter(
            listing=listing,
            expires_at__lt=now,
        )
    )
    for reservation in expired:
        expire_hold(reservation=reservation)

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


@transaction.atomic
def assert_free_for_pay(*, listing: Listing) -> Listing:
    """Lock listing; require active and not already rented (pay may win)."""
    listing = Listing.objects.select_for_update().get(pk=listing.pk)
    if listing.status == Listing.Status.RENTED:
        raise ListingAvailabilityError(
            "Listing is already rented.",
            field="listing_id",
        )
    if listing.status != Listing.Status.ACTIVE:
        raise ListingAvailabilityError(
            "Listing is not available for payment.",
            field="listing_id",
        )
    return listing


@transaction.atomic
def on_paid(*, order) -> None:
    """First pay wins: mark rented, supersede sibling pendings, drop winner hold."""
    from apps.orders.models import Order

    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.ACTIVE:
        listing.status = Listing.Status.RENTED
        listing.save(update_fields=["status", "updated_at"])

    siblings = Order.objects.filter(
        listing_id=listing.pk,
        status=Order.Status.PENDING,
    ).exclude(pk=order.pk)
    for sibling in siblings:
        sibling.cancel_superseded()

    ListingReservation.objects.filter(
        listing=listing,
        buyer_id=order.buyer_id,
    ).delete()


@transaction.atomic
def on_released(*, order) -> None:
    """Return listing to active after complete or force-cancel."""
    listing = Listing.objects.select_for_update().get(pk=order.listing_id)
    if listing.status == Listing.Status.RENTED:
        listing.status = Listing.Status.ACTIVE
        listing.save(update_fields=["status", "updated_at"])
