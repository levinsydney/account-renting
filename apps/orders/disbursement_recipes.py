"""Force-cancel reason → disbursement recipe (Order lifecycle policy).

Outbound disbursement understands recipes only — never blame codes.
See CONTEXT.md: Disbursement recipe.
"""

from __future__ import annotations

from django.db import models


class DisbursementRecipe(models.TextChoices):
    """Money-out intent after force-cancel (not blame)."""

    FULL_REFUND_TO_BUYER = "full_refund_to_buyer", "Full refund to buyer"
    CANCELLATION_PAYOUT_TO_SELLER = (
        "cancellation_payout_to_seller",
        "Cancellation payout to seller",
    )


# Reasons that pay the seller (rent net commission + deposit).
_SELLER_PAYOUT_REASONS = frozenset({"buyer_fault"})


def disbursement_recipe_for_force_cancel_reason(reason: str) -> str:
    """Map ForceCancelReason value → DisbursementRecipe value.

    Caller must reject ``other`` before mapping (ambiguous money path).
    """
    if reason in _SELLER_PAYOUT_REASONS:
        return DisbursementRecipe.CANCELLATION_PAYOUT_TO_SELLER.value
    return DisbursementRecipe.FULL_REFUND_TO_BUYER.value
