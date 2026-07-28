"""Personal home summary for the logged-in user (我的)."""

from dataclasses import dataclass
from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser

from apps.listings.models import Listing
from apps.orders.models import Order
from apps.users.services.wallet import get_or_create_profile

_OPEN_ORDER_STATUSES = (
    Order.Status.PENDING,
    Order.Status.PAID,
    Order.Status.LOGIN_PUSHED,
    Order.Status.ASSET_VERIFICATION,
    Order.Status.ACTIVE_RENTAL,
)


@dataclass(frozen=True)
class PersonalSummary:
    active_listings_count: int
    open_orders_as_buyer: int
    open_orders_as_seller: int
    balance: Decimal  # UserProfile.balance (seller wallet)


def get_personal_summary(*, user: AbstractBaseUser) -> PersonalSummary:
    return PersonalSummary(
        active_listings_count=Listing.objects.filter(
            seller=user,
            status=Listing.Status.ACTIVE,
        ).count(),
        open_orders_as_buyer=Order.objects.filter(
            buyer=user,
            status__in=_OPEN_ORDER_STATUSES,
        ).count(),
        open_orders_as_seller=Order.objects.filter(
            seller=user,
            status__in=_OPEN_ORDER_STATUSES,
        ).count(),
        balance=get_or_create_profile(user=user).balance,
    )
