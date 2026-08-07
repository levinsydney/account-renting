"""Public money-module names: inbound payment vs outbound disbursement.

Seams (confirmed):
- apps.payments.services.inbound_payment (InboundPaymentError, mark_payment_succeeded*)
- apps.payments.services.outbound_disbursement (OutboundDisbursementError, on_order_*, execute, reject)
- apps.orders.disbursement_recipes (DisbursementRecipe, disbursement_recipe_for_force_cancel_reason)
- Old module paths must not import (hard cut).
"""

import importlib.util

import pytest


def test_inbound_payment_module_public_api():
    mod = importlib.import_module("apps.payments.services.inbound_payment")
    assert hasattr(mod, "InboundPaymentError")
    assert hasattr(mod, "mark_payment_succeeded")
    assert hasattr(mod, "mark_payment_succeeded_by_external_id")
    assert not hasattr(mod, "PaymentCaptureError")


def test_outbound_disbursement_module_public_api():
    mod = importlib.import_module("apps.payments.services.outbound_disbursement")
    assert hasattr(mod, "OutboundDisbursementError")
    assert hasattr(mod, "on_order_completed")
    assert hasattr(mod, "on_order_force_cancelled")
    assert hasattr(mod, "execute")
    assert hasattr(mod, "reject")
    assert hasattr(mod, "maybe_mark_order_refunded")
    assert not hasattr(mod, "SettlementError")


def test_disbursement_recipe_module_public_api():
    mod = importlib.import_module("apps.orders.disbursement_recipes")
    assert hasattr(mod, "DisbursementRecipe")
    assert hasattr(mod, "disbursement_recipe_for_force_cancel_reason")
    assert not hasattr(mod, "SettlementRecipe")
    assert not hasattr(mod, "settlement_recipe_for_force_cancel_reason")

    assert mod.DisbursementRecipe.FULL_REFUND_TO_BUYER.value == "full_refund_to_buyer"
    assert (
        mod.DisbursementRecipe.CANCELLATION_PAYOUT_TO_SELLER.value
        == "cancellation_payout_to_seller"
    )
    assert (
        mod.disbursement_recipe_for_force_cancel_reason("buyer_fault")
        == "cancellation_payout_to_seller"
    )
    assert (
        mod.disbursement_recipe_for_force_cancel_reason("seller_fault")
        == "full_refund_to_buyer"
    )


@pytest.mark.parametrize(
    "module_path",
    [
        "apps.payments.services.payment_capture",
        "apps.payments.services.settlement",
        "apps.payments.services.settle",
        "apps.orders.settlement_recipes",
    ],
)
def test_old_money_module_paths_removed(module_path: str):
    assert importlib.util.find_spec(module_path) is None


def test_payments_facade_exports_new_error_names():
    from apps.payments.services import (
        InboundPaymentError,
        OutboundDisbursementError,
        execute,
        mark_payment_succeeded,
        on_order_completed,
    )

    assert issubclass(InboundPaymentError, Exception)
    assert issubclass(OutboundDisbursementError, Exception)
    assert callable(mark_payment_succeeded)
    assert callable(on_order_completed)
    assert callable(execute)
