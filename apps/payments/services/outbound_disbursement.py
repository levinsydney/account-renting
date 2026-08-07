"""Outbound disbursement: money-out queue, Manager execute/reject, refunded honesty.

Scope: money-out only. Checkout / webhook / mark_as_paid live elsewhere.

Public interface:
  on_order_completed(order)
  on_order_force_cancelled(order, recipe)
  execute(disbursement)
  reject(disbursement, reason=…)
"""

from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.orders.disbursement_recipes import DisbursementRecipe
from apps.orders.models import Order
from apps.payments.gateways import RefundRequest, get_payment_gateway
from apps.payments.models import Disbursement, Payment
from apps.users.services.wallet import credit_balance
from common.errors import DomainError

_TWO_PLACES = Decimal("0.01")

# Disbursement types that return money to the buyer (drive refunded status).
_BUYER_BOUND_TYPES = frozenset({
    Disbursement.Type.DEPOSIT_REFUND,
    Disbursement.Type.FULL_REFUND,
})

# Snapshot fields outbound disbursement may use for money math (place-time freezes).
# Not a hard runtime check — documentation of the allow-list (Decision 5).
_ORDER_MONEY_SNAPSHOT_FIELDS = (
    "rent",
    "deposit",
    "commission_rate",
    "handling_fee_amount",
    "buyer_id",
    "seller_id",
)


class OutboundDisbursementError(DomainError):
    """Money-out policy / execution failure."""


def _latest_succeeded_payment(order: Order) -> Payment | None:
    return (
        Payment.objects.filter(order=order, status=Payment.Status.SUCCEEDED)
        .order_by("-succeeded_at", "-id")
        .first()
    )


@transaction.atomic
def on_order_completed(*, order: Order) -> list[Disbursement]:
    """Idempotently queue deposit_refund + seller_payout for a completed order.

    Skips if there was no successful Payment. Does not auto-execute —
    Manager approves later.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.COMPLETED:
        return list(order.disbursements.all())

    payment = _latest_succeeded_payment(order)
    if payment is None:
        return []

    created: list[Disbursement] = []

    if order.deposit > 0:
        d, was_created = Disbursement.objects.get_or_create(
            order=order,
            type=Disbursement.Type.DEPOSIT_REFUND,
            defaults={
                "payment": payment,
                "user_id": order.buyer_id,
                "amount": order.deposit,
                "currency": "CNY",
                "status": Disbursement.Status.PENDING_APPROVAL,
                "notes": "Deposit return after rental completed",
            },
        )
        if was_created:
            created.append(d)

    if order.rent > 0:
        payout = (order.rent * (Decimal("1") - order.commission_rate)).quantize(
            _TWO_PLACES
        )
        d, was_created = Disbursement.objects.get_or_create(
            order=order,
            type=Disbursement.Type.SELLER_PAYOUT,
            defaults={
                "payment": payment,
                "user_id": order.seller_id,
                "amount": payout,
                "currency": "CNY",
                "status": Disbursement.Status.PENDING_APPROVAL,
                "notes": "Seller rent after rental completed",
            },
        )
        if was_created:
            created.append(d)

    return created


@transaction.atomic
def on_order_force_cancelled(
    *, order: Order, recipe: str
) -> Disbursement | None:
    """Queue money-out for a force-cancelled order from a disbursement recipe.

    Recipes (Order lifecycle owns mapping from ForceCancelReason):
      full_refund_to_buyer → full_refund (rent + handling + deposit)
      cancellation_payout_to_seller → rent net commission + deposit to seller

    Only if a successful Payment exists. pending_approval only.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.CANCELLED:
        return None

    payment = _latest_succeeded_payment(order)
    if payment is None:
        return None

    if recipe == DisbursementRecipe.CANCELLATION_PAYOUT_TO_SELLER.value:
        payout = (order.rent * (Decimal("1") - order.commission_rate)).quantize(
            _TWO_PLACES
        )
        amount = payout + order.deposit
        if amount <= 0:
            return None
        d, _ = Disbursement.objects.get_or_create(
            order=order,
            type=Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER,
            defaults={
                "payment": payment,
                "user_id": order.seller_id,
                "amount": amount,
                "currency": "CNY",
                "status": Disbursement.Status.PENDING_APPROVAL,
                "notes": "Cancellation payout to seller (buyer_fault recipe)",
            },
        )
        return d

    if recipe == DisbursementRecipe.FULL_REFUND_TO_BUYER.value:
        amount = order.rent + order.handling_fee_amount + order.deposit
        if amount <= 0:
            return None
        d, _ = Disbursement.objects.get_or_create(
            order=order,
            type=Disbursement.Type.FULL_REFUND,
            defaults={
                "payment": payment,
                "user_id": order.buyer_id,
                "amount": amount,
                "currency": "CNY",
                "status": Disbursement.Status.PENDING_APPROVAL,
                "notes": "Full refund after force-cancel",
            },
        )
        return d

    raise OutboundDisbursementError(f"Unknown disbursement recipe: {recipe}.")


@transaction.atomic
def reject(*, disbursement: Disbursement, reason: str = "") -> Disbursement:
    d = Disbursement.objects.select_for_update().get(pk=disbursement.pk)
    if d.status != Disbursement.Status.PENDING_APPROVAL:
        raise OutboundDisbursementError(
            "Only pending_approval disbursements can be rejected."
        )
    d.status = Disbursement.Status.REJECTED
    d.rejection_reason = reason or "Rejected by manager"
    d.save(update_fields=["status", "rejection_reason", "updated_at"])
    return d


@transaction.atomic
def execute(*, disbursement: Disbursement) -> Disbursement:
    """Approve then execute: gateway refund or seller wallet credit."""
    d = (
        Disbursement.objects.select_for_update()
        .select_related("payment", "user", "order")
        .get(pk=disbursement.pk)
    )
    if d.status == Disbursement.Status.EXECUTED:
        return d
    if d.status not in (
        Disbursement.Status.PENDING_APPROVAL,
        Disbursement.Status.APPROVED,
        Disbursement.Status.FAILED,
    ):
        raise OutboundDisbursementError(
            f"Cannot execute disbursement in status={d.status}."
        )

    now = timezone.now()
    if d.status == Disbursement.Status.PENDING_APPROVAL:
        d.status = Disbursement.Status.APPROVED
        d.approved_at = now
        d.save(update_fields=["status", "approved_at", "updated_at"])

    try:
        if d.type in (
            Disbursement.Type.DEPOSIT_REFUND,
            Disbursement.Type.FULL_REFUND,
        ):
            _execute_gateway_refund(d)
        elif d.type in (
            Disbursement.Type.SELLER_PAYOUT,
            Disbursement.Type.CANCELLATION_PAYOUT_TO_SELLER,
        ):
            credit_balance(user=d.user, amount=d.amount)
        else:
            raise OutboundDisbursementError(f"Unknown disbursement type={d.type}.")
    except OutboundDisbursementError:
        d.status = Disbursement.Status.FAILED
        d.save(update_fields=["status", "updated_at"])
        raise
    except Exception as exc:
        d.status = Disbursement.Status.FAILED
        d.notes = (d.notes + f" | execute error: {exc}")[:255]
        d.save(update_fields=["status", "notes", "updated_at"])
        raise OutboundDisbursementError(str(exc)) from exc

    d.status = Disbursement.Status.EXECUTED
    d.executed_at = timezone.now()
    d.save(update_fields=["status", "executed_at", "external_refund_id", "updated_at"])

    from apps.payments.signals import disbursement_executed

    disbursement_executed.send(sender=Disbursement, disbursement=d)
    return d


def _execute_gateway_refund(d: Disbursement) -> None:
    payment = d.payment
    if payment is None:
        payment = (
            Payment.objects.filter(
                order_id=d.order_id,
                status=Payment.Status.SUCCEEDED,
            )
            .order_by("-succeeded_at", "-id")
            .first()
        )
    if payment is None or not payment.external_id:
        raise OutboundDisbursementError("No succeeded payment to refund against.")

    gateway = get_payment_gateway()
    result = gateway.refund(
        RefundRequest(
            external_payment_id=payment.external_id,
            amount=d.amount,
            reason=d.notes or d.type,
        )
    )
    if result.status != "succeeded":
        raise OutboundDisbursementError("Gateway refund failed.")
    d.external_refund_id = result.external_refund_id


def maybe_mark_order_refunded(*, disbursement: Disbursement) -> None:
    """After a buyer-bound execute, mark Order refunded if all buyer-bound are done.

    Seller-bound disbursements do not block this transition.
    """
    if disbursement.type not in _BUYER_BOUND_TYPES:
        return

    order = disbursement.order
    if order.status not in (Order.Status.COMPLETED, Order.Status.CANCELLED):
        return

    buyer_disbursements = order.disbursements.filter(type__in=_BUYER_BOUND_TYPES)
    if not buyer_disbursements.exists():
        return

    all_executed = not buyer_disbursements.exclude(
        status=Disbursement.Status.EXECUTED
    ).exists()

    if all_executed:
        order.mark_refunded()
