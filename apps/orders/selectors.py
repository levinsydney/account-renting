"""Read queries for orders."""

from django.contrib.auth.models import AbstractBaseUser
from django.db.models import Q, QuerySet

from apps.orders.models import Order


def orders_for_participant(
    user: AbstractBaseUser,
    *,
    role: str | None = None,
) -> QuerySet[Order]:
    """Orders where user is buyer and/or seller.

    role: 'buyer' | 'seller' | None (both).
    """
    qs = Order.objects.select_related("listing", "buyer", "seller")
    if role == "buyer":
        return qs.filter(buyer=user)
    if role == "seller":
        return qs.filter(seller=user)
    return qs.filter(Q(buyer=user) | Q(seller=user))


def order_for_participant(user: AbstractBaseUser, order_id: int) -> Order | None:
    return (
        Order.objects.select_related("listing", "buyer", "seller")
        .filter(Q(buyer=user) | Q(seller=user), pk=order_id)
        .first()
    )
