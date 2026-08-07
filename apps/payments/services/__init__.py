"""Payments services facade (inbound payment + outbound disbursement)."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order
from apps.payments.services.checkout import create_order_payment
from apps.payments.services.inbound_payment import (
    InboundPaymentError,
    mark_payment_succeeded,
    mark_payment_succeeded_by_external_id,
)
from apps.payments.services.outbound_disbursement import (
    OutboundDisbursementError,
    execute,
    on_order_completed,
    on_order_force_cancelled,
    reject,
)

__all__ = [
    "create_order_payment",
    "mark_payment_succeeded",
    "mark_payment_succeeded_by_external_id",
    "on_order_completed",
    "on_order_force_cancelled",
    "execute",
    "reject",
    "simulate_pay",
    "InboundPaymentError",
    "OutboundDisbursementError",
]


@transaction.atomic
def simulate_pay(*, order: Order, actor: AbstractBaseUser) -> Order:
    """One-shot pay helper: create payment via gateway + mark succeeded."""
    payment = create_order_payment(order=order, buyer=actor)
    payment = mark_payment_succeeded(payment=payment)
    return Order.objects.get(pk=payment.order_id)
