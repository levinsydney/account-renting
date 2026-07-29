"""Unified Payments services facade."""

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order
from apps.payments.services.checkout import create_order_payment
from apps.payments.services.disbursements import (
    ensure_completion_disbursements,
    ensure_force_cancel_disbursements,
)
from apps.payments.services.execute_disbursement import (
    DisbursementError,
    approve_and_execute_disbursement,
    reject_disbursement,
)
from apps.payments.services.settle import (
    PaymentSettleError,
    mark_payment_succeeded,
    mark_payment_succeeded_by_external_id,
)

__all__ = [
    "create_order_payment",
    "mark_payment_succeeded",
    "mark_payment_succeeded_by_external_id",
    "ensure_completion_disbursements",
    "ensure_force_cancel_disbursements",
    "approve_and_execute_disbursement",
    "reject_disbursement",
    "simulate_pay",
    "PaymentSettleError",
    "DisbursementError",
]


@transaction.atomic
def simulate_pay(*, order: Order, actor: AbstractBaseUser) -> Order:
    """One-shot pay helper: create payment via gateway + mark succeeded."""
    payment = create_order_payment(order=order, buyer=actor)
    payment = mark_payment_succeeded(payment=payment)
    return Order.objects.get(pk=payment.order_id)
