"""Signal adapters into outbound disbursement (policy-free)."""

from django.dispatch import receiver

from apps.orders.disbursement_recipes import DisbursementRecipe
from apps.orders.signals import order_completed, order_force_cancelled
from apps.payments.services.outbound_disbursement import (
    maybe_mark_order_refunded,
    on_order_completed,
    on_order_force_cancelled,
)
from apps.payments.signals import disbursement_executed


@receiver(order_completed)
def handle_order_completed_disbursements(sender, order, **kwargs):
    on_order_completed(order=order)


@receiver(order_force_cancelled)
def handle_order_force_cancelled_disbursement(
    sender, order, reason=None, recipe=None, **kwargs
):
    """Queue money-out from disbursement recipe (Order maps reason → recipe)."""
    if recipe is None:
        # Defensive: older emitters without recipe — treat as buyer full refund
        # only if reason missing too would be wrong; prefer explicit recipe.
        recipe = DisbursementRecipe.FULL_REFUND_TO_BUYER.value
    on_order_force_cancelled(order=order, recipe=recipe)


@receiver(disbursement_executed)
def handle_disbursement_executed_refund_check(sender, disbursement, **kwargs):
    maybe_mark_order_refunded(disbursement=disbursement)
