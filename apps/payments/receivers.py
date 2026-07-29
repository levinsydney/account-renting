"""Signal receivers for payments app."""

from django.dispatch import receiver

from apps.orders.signals import order_completed, order_force_cancelled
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
