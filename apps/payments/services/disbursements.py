"""Create Disbursement rows (pending Manager approval)."""

from django.db import transaction

from apps.orders.models import Order
from apps.payments.models import Disbursement, Payment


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
        d, was_created = Disbursement.objects.get_or_create(
            order=order,
            type=Disbursement.Type.SELLER_PAYOUT,
            defaults={
                "payment": payment,
                "user_id": order.seller_id,
                "amount": order.rent,
                "currency": "CNY",
                "status": Disbursement.Status.PENDING_APPROVAL,
                "notes": "Seller rent after rental completed",
            },
        )
        if was_created:
            created.append(d)

    return created


@transaction.atomic
def ensure_force_cancel_full_refund(*, order: Order) -> Disbursement | None:
    """Idempotently create full_refund (rent+deposit) after Manager force-cancel.

    Only if a successful Payment exists and total > 0. pending_approval only.
    """
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status != Order.Status.CANCELLED:
        return None

    payment = _latest_succeeded_payment(order)
    if payment is None:
        return None

    amount = order.rent + order.deposit
    if amount <= 0:
        return None

    d, was_created = Disbursement.objects.get_or_create(
        order=order,
        type=Disbursement.Type.FULL_REFUND,
        defaults={
            "payment": payment,
            "user_id": order.buyer_id,
            "amount": amount,
            "currency": "CNY",
            "status": Disbursement.Status.PENDING_APPROVAL,
            "notes": "Full refund after Manager force-cancel",
        },
    )
    return d if was_created else d
