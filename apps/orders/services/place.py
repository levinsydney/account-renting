"""Place a pending order on an active listing."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.listings.models import Listing
from apps.orders.models import Order


class OrderValidationError(Exception):
    def __init__(self, message: str, *, field: str | None = None) -> None:
        self.message = message
        self.field = field
        super().__init__(message)


@transaction.atomic
def place_order(*, buyer: AbstractBaseUser, listing: Listing) -> Order:
    listing = Listing.objects.select_for_update().select_related("seller").get(pk=listing.pk)

    if listing.status != Listing.Status.ACTIVE:
        raise OrderValidationError("Listing is not available for order.", field="listing_id")
    if listing.seller_id == buyer.pk:
        raise OrderValidationError("You cannot order your own listing.", field="listing_id")

    return Order.objects.create(
        listing=listing,
        buyer=buyer,
        seller_id=listing.seller_id,
        rent=listing.rent,
        deposit=listing.deposit,
        rental_days=listing.rental_days,
        status=Order.Status.PENDING,
    )
