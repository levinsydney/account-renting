"""Signal receivers for payments app."""

from django.dispatch import receiver

from apps.orders.signals import order_completed, order_force_cancelled
from apps.payments.signals import disbursement_executed
from apps.payments.services.disbursements import (
    ensure_completion_disbursements,
    ensure_force_cancel_disbursements,
)


@receiver(order_completed)
def handle_order_completed_disbursements(sender, order, **kwargs):
    """Idempotently create deposit refund and seller payout upon order completion."""
    ensure_completion_disbursements(order=order)


@receiver(order_force_cancelled)
def handle_order_force_cancelled_disbursement(sender, order, reason=None, **kwargs):
    """Create disbursements based on force-cancel reason.

    reason comes from force_cancel(reason) or report_asset_mismatch
    (which passes seller_fault).
    """
    if reason is None:
        reason = "seller_fault"
    ensure_force_cancel_disbursements(order=order, reason=reason)


# Disbursement types that represent money returning to the buyer.
_BUYER_BOUND_TYPES = frozenset({
    "deposit_refund",
    "full_refund",
})


@receiver(disbursement_executed)
def handle_disbursement_executed_refund_check(sender, disbursement, **kwargs):
    """After a buyer-bound disbursement is executed, check if order should be refunded.

    Transitions the order to 'refunded' only when ALL buyer-bound disbursements
    are executed. Seller-bound disbursements (seller_payout, cancellation_payout_to_seller)
    do NOT block the refund transition.
    """
    from apps.orders.models import Order
    from apps.payments.models import Disbursement

    order = disbursement.order

    # Only buyer-bound disbursements can trigger the refund check
    if disbursement.type not in _BUYER_BOUND_TYPES:
        return

    # Order must be in a pre-refund state
    if order.status not in (Order.Status.COMPLETED, Order.Status.CANCELLED):
        return

    # Are all buyer-bound disbursements executed?
    buyer_disbursements = order.disbursements.filter(
        type__in=_BUYER_BOUND_TYPES
    )
    if not buyer_disbursements.exists():
        return

    all_executed = not buyer_disbursements.exclude(
        status=Disbursement.Status.EXECUTED
    ).exists()

    if all_executed:
        order.mark_refunded()
