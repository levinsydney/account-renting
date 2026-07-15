"""Manager approve/reject and execute Disbursements."""

from django.db import transaction
from django.utils import timezone

from apps.payments.gateways import RefundRequest, get_payment_gateway
from apps.payments.models import Disbursement, Payment
from apps.users.services.wallet import credit_balance


class DisbursementError(Exception):
    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(message)


@transaction.atomic
def reject_disbursement(*, disbursement: Disbursement, reason: str = "") -> Disbursement:
    d = Disbursement.objects.select_for_update().get(pk=disbursement.pk)
    if d.state != Disbursement.State.PENDING_APPROVAL:
        raise DisbursementError("Only pending_approval disbursements can be rejected.")
    d.state = Disbursement.State.REJECTED
    d.rejection_reason = reason or "Rejected by manager"
    d.save(update_fields=["state", "rejection_reason", "updated_at"])
    return d


@transaction.atomic
def approve_and_execute_disbursement(*, disbursement: Disbursement) -> Disbursement:
    """Approve then execute: gateway refund or seller wallet credit."""
    d = (
        Disbursement.objects.select_for_update()
        .select_related("payment", "user", "order")
        .get(pk=disbursement.pk)
    )
    if d.state == Disbursement.State.EXECUTED:
        return d
    if d.state not in (
        Disbursement.State.PENDING_APPROVAL,
        Disbursement.State.APPROVED,
        Disbursement.State.FAILED,
    ):
        raise DisbursementError(
            f"Cannot execute disbursement in state={d.state}."
        )

    now = timezone.now()
    if d.state == Disbursement.State.PENDING_APPROVAL:
        d.state = Disbursement.State.APPROVED
        d.approved_at = now
        d.save(update_fields=["state", "approved_at", "updated_at"])

    try:
        if d.type in (
            Disbursement.Type.DEPOSIT_REFUND,
            Disbursement.Type.FULL_REFUND,
        ):
            _execute_gateway_refund(d)
        elif d.type == Disbursement.Type.SELLER_PAYOUT:
            credit_balance(user=d.user, amount=d.amount)
        else:
            raise DisbursementError(f"Unknown disbursement type={d.type}.")
    except Exception as exc:
        d.state = Disbursement.State.FAILED
        d.notes = (d.notes + f" | execute error: {exc}")[:255]
        d.save(update_fields=["state", "notes", "updated_at"])
        raise DisbursementError(str(exc)) from exc

    d.state = Disbursement.State.EXECUTED
    d.executed_at = timezone.now()
    d.save(update_fields=["state", "executed_at", "external_refund_id", "updated_at"])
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
        raise DisbursementError("No succeeded payment to refund against.")

    gateway = get_payment_gateway()
    result = gateway.refund(
        RefundRequest(
            external_payment_id=payment.external_id,
            amount=d.amount,
            reason=d.notes or d.type,
        )
    )
    if result.status != "succeeded":
        raise DisbursementError("Gateway refund failed.")
    d.external_refund_id = result.external_refund_id
