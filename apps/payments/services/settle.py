"""Mark payment succeeded and apply order paid side effects."""

from django.db import transaction
from django.utils import timezone

from apps.orders.errors import OrderPayError
from apps.orders.services import apply_successful_payment_to_order

from apps.payments.models import Payment
from common.errors import DomainError


class PaymentSettleError(DomainError):
    pass


@transaction.atomic
def mark_payment_succeeded(*, payment: Payment) -> Payment:
    """Idempotent: second call returns same succeeded payment without re-applying if already done."""
    payment = Payment.objects.select_for_update().select_related("order").get(pk=payment.pk)

    if payment.status == Payment.Status.SUCCEEDED:
        # Ensure order side effects exist (e.g. after partial failure recovery)
        try:
            apply_successful_payment_to_order(order=payment.order)
        except OrderPayError:
            pass
        return payment

    if payment.status == Payment.Status.FAILED:
        raise PaymentSettleError("Cannot succeed a failed payment.")

    try:
        apply_successful_payment_to_order(order=payment.order)
    except OrderPayError:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status", "updated_at"])
        raise

    payment.status = Payment.Status.SUCCEEDED
    payment.succeeded_at = timezone.now()
    payment.save(update_fields=["status", "succeeded_at", "updated_at"])
    return payment


@transaction.atomic
def mark_payment_succeeded_by_external_id(
    *,
    provider: str,
    external_id: str,
) -> Payment:
    try:
        payment = Payment.objects.select_for_update().get(
            provider=provider,
            external_id=external_id,
        )
    except Payment.DoesNotExist as exc:
        raise PaymentSettleError("Payment not found for external id.") from exc
    return mark_payment_succeeded(payment=payment)
