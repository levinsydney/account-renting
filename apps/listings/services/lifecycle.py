"""Listing status transitions (Manager-driven in Phase A)."""

from django.db import transaction

from apps.listings.models import Listing
from common.errors import DomainError


class ListingLifecycleError(DomainError):
    """Invalid listing status transition."""


@transaction.atomic
def approve_listing(*, listing: Listing) -> Listing:
    if listing.status != Listing.Status.PENDING_REVIEW:
        raise ListingLifecycleError("Only pending_review listings can be approved.")
    listing.status = Listing.Status.ACTIVE
    listing.save(update_fields=["status", "updated_at"])
    return listing


@transaction.atomic
def reject_listing(*, listing: Listing) -> Listing:
    if listing.status != Listing.Status.PENDING_REVIEW:
        raise ListingLifecycleError("Only pending_review listings can be rejected.")
    listing.status = Listing.Status.REJECTED
    listing.save(update_fields=["status", "updated_at"])
    return listing
