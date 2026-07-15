"""Buyer cancel while pending (Phase A)."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order


class OrderCancelError(Exception):
    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        self.message = message
        self.forbidden = forbidden
        super().__init__(message)


@transaction.atomic
def cancel_pending_order(*, order: Order, actor: AbstractBaseUser) -> Order:
    order = Order.objects.select_for_update().get(pk=order.pk)

    if order.buyer_id != actor.pk:
        raise OrderCancelError("Only the buyer can cancel this order.", forbidden=True)
    if order.status != Order.Status.PENDING:
        raise OrderCancelError("Only pending orders can be cancelled by the buyer.")

    order.status = Order.Status.CANCELLED
    order.save(update_fields=["status", "updated_at"])
    return order
