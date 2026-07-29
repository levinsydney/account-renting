"""Create Disbursement rows (pending Manager approval)."""

from decimal import Decimal

from django.db import transaction

from apps.orders.models import Order
from apps.payments.models import Disbursement, Payment

_TWO_PLACES = Decimal("0.01")


def _latest_succeeded_payment(order: Order) -> Payment | None:
    return (
        Payment.objects.filter(order=order, status=Payment.Status.SUCCEEDED)
        .order_by("-succeeded_at", "-id")
        .first()
    )


@transaction.atomic
def ensure_completion_disbursements(*, order: Order) -> list[Disbursement]:
    """Idempotently create deposit_refund + seller_payout for a completed order.

    Skips if there was no successful Payment (nothing to pay out).
    Does not auto-execute — Manager approves later (ticket 06).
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
        payout = (order.rent * (Decimal("1") - order.commission_rate)).quantize(_TWO_PLACES)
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
def ensure_force_cancel_disbursements(
    *, order: Order, reason: str
) -> Disbursement | None:
    """Create disbursements based on force-cancel reason.

    buyer_fault → cancellation_payout_to_seller (rent net commission + deposit to seller).
    seller_fault/mutual_agree/platform_error/safety_fraud → full_refund to buyer.
    Only if a successful Payment exists. pending_approval only.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.CANCELLED:
        return None

    payment = _latest_succeeded_payment(order)
    if payment is None:
        return None

    if reason == Order.ForceCancelReason.BUYER_FAULT.value:
        payout = (order.rent * (Decimal("1") - order.commission_rate)).quantize(_TWO_PLACES)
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
                "notes": "Cancellation payout to seller (buyer_fault)",
            },
        )
        return d

    # All other valid reasons → full_refund to buyer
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
            "notes": f"Full refund after force-cancel ({reason})",
        },
    )
    return d
