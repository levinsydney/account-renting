"""Dual login confirmation after paid (no auto-confirm of the other party)."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction
from django.utils import timezone

from apps.orders.models import Order


class OrderConfirmLoginError(Exception):
    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        self.message = message
        self.forbidden = forbidden
        super().__init__(message)


@transaction.atomic
def confirm_login(*, order: Order, actor: AbstractBaseUser) -> Order:
    """Record actor's login confirm; set active when both parties have confirmed.

    Idempotent if the same party confirms again while still paid/active.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)

    is_buyer = actor.pk == order.buyer_id
    is_seller = actor.pk == order.seller_id
    if not is_buyer and not is_seller:
        raise OrderConfirmLoginError("Not a participant on this order.", forbidden=True)

    if order.status == Order.Status.ACTIVE:
        # Already fully confirmed — idempotent no-op
        return order

    if order.status != Order.Status.PAID:
        raise OrderConfirmLoginError("Login can only be confirmed on paid orders.")

    now = timezone.now()
    update_fields = ["updated_at"]

    if is_buyer:
        if order.buyer_confirmed_at is None:
            order.buyer_confirmed_at = now
            update_fields.append("buyer_confirmed_at")
    else:
        if order.seller_confirmed_at is None:
            order.seller_confirmed_at = now
            update_fields.append("seller_confirmed_at")

    if order.buyer_confirmed_at and order.seller_confirmed_at:
        order.status = Order.Status.ACTIVE
        update_fields.append("status")

    order.save(update_fields=update_fields)
    return order
