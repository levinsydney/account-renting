"""Backward-compatible one-shot pay for Phase A clients / tests.

Creates a Fake checkout payment and immediately marks it succeeded.
"""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order
from apps.payments.services.checkout import PaymentCheckoutError, create_order_payment
from apps.payments.services.settle import PaymentSettleError, mark_payment_succeeded


class OrderPayError(Exception):
    """Alias shape used by order views (forbidden flag)."""

    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        self.message = message
        self.forbidden = forbidden
        super().__init__(message)


@transaction.atomic
def simulate_pay(*, order: Order, actor: AbstractBaseUser) -> Order:
    """Compat: create payment via gateway + mark succeeded in one step."""
    try:
        payment = create_order_payment(order=order, buyer=actor)
        payment = mark_payment_succeeded(payment=payment)
    except PaymentCheckoutError as exc:
        raise OrderPayError(exc.message, forbidden=exc.forbidden) from exc
    except PaymentSettleError as exc:
        raise OrderPayError(exc.message) from exc
    # Refresh — payment.order may be a stale cached instance
    return Order.objects.get(pk=payment.order_id)
