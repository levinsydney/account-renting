"""Read queries for listings."""

from django.contrib.auth.models import AbstractBaseUser
from django.db.models import QuerySet

from apps.listings.models import Listing


def active_listings() -> QuerySet[Listing]:
    return Listing.objects.filter(status=Listing.Status.ACTIVE).select_related(
        "offering",
        "offering__game",
        "offering__service_type",
        "seller",
    )


def listings_for_seller(seller: AbstractBaseUser) -> QuerySet[Listing]:
    return Listing.objects.filter(seller=seller).select_related(
        "offering",
        "offering__game",
        "offering__service_type",
    )
