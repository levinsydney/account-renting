"""Manager approve/reject and execute Disbursements."""

from django.db import transaction
from django.utils import timezone

from apps.payments.gateways import RefundRequest, get_payment_gateway
from apps.payments.models import Disbursement, Payment
from apps.users.services.wallet import credit_balance
from common.errors import DomainError


class DisbursementError(DomainError):
    pass


@transaction.atomic
def reject_disbursement(*, disbursement: Disbursement, reason: str = "") -> Disbursement:
    d = Disbursement.objects.select_for_update().get(pk=disbursement.pk)
    if d.status != Disbursement.Status.PENDING_APPROVAL:
        raise DisbursementError("Only pending_approval disbursements can be rejected.")
    d.status = Disbursement.Status.REJECTED
    d.rejection_reason = reason or "Rejected by manager"
    d.save(update_fields=["status", "rejection_reason", "updated_at"])
    return d


@transaction.atomic
def approve_and_execute_disbursement(*, disbursement: Disbursement) -> Disbursement:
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
        raise DisbursementError(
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
            raise DisbursementError(f"Unknown disbursement type={d.type}.")
    except Exception as exc:
        d.status = Disbursement.Status.FAILED
        d.notes = (d.notes + f" | execute error: {exc}")[:255]
        d.save(update_fields=["status", "notes", "updated_at"])
        raise DisbursementError(str(exc)) from exc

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
