"""Backward-compatible one-shot pay for Phase A clients / tests.

Creates a Fake checkout payment and immediately marks it succeeded.
"""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order
from apps.payments.services.checkout import create_order_payment
from apps.payments.services.settle import mark_payment_succeeded


@transaction.atomic
def simulate_pay(*, order: Order, actor: AbstractBaseUser) -> Order:
    """Compat: create payment via gateway + mark succeeded in one step."""
    payment = create_order_payment(order=order, buyer=actor)
    payment = mark_payment_succeeded(payment=payment)
    # Refresh — payment.order may be a stale cached instance
    return Order.objects.get(pk=payment.order_id)
