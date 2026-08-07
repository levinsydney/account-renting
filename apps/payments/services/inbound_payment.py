"""Inbound payment (money-in): mark Payment succeeded and drive Order paid.

Not outbound disbursement (money-out). See CONTEXT.md Inbound payment; ADR 0018 / 0019.
"""

from django.db import transaction
from django.utils import timezone

from apps.listings.services.availability import (
    ListingAvailabilityError,
    assert_free_for_pay,
)
from apps.orders.errors import OrderPayError
from apps.orders.models import Order
from apps.payments.models import Payment
from common.errors import DomainError


class InboundPaymentError(DomainError):
    """Money-in (inbound payment) failure."""


def mark_payment_succeeded(*, payment: Payment) -> Payment:
    """Idempotent: assert listing free, mark Order paid, then Payment succeeded.

    On Order/listing failure, Payment is marked failed (committed) then the
    domain error is re-raised outside the write transaction as InboundPaymentError.
    """
    failure: Exception | None = None

    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("order", "order__listing")
            .get(pk=payment.pk)
        )

        if payment.status == Payment.Status.SUCCEEDED:
            # Already confirmed and order advanced — pure no-op (listing may be rented).
            if payment.order.status != Order.Status.PENDING:
                return payment
            # Recovery: Payment succeeded but Order still pending.
            try:
                assert_free_for_pay(listing=payment.order.listing)
                payment.order.mark_as_paid()
            except (OrderPayError, ListingAvailabilityError):
                pass
            return payment

        if payment.status == Payment.Status.FAILED:
            raise InboundPaymentError("Cannot succeed a failed payment.")

        try:
            assert_free_for_pay(listing=payment.order.listing)
            payment.order.mark_as_paid()
        except ListingAvailabilityError as exc:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status", "updated_at"])
            failure = InboundPaymentError(exc.message)
        except OrderPayError as exc:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status", "updated_at"])
            failure = InboundPaymentError(exc.message)
        else:
            payment.status = Payment.Status.SUCCEEDED
            payment.succeeded_at = timezone.now()
            payment.save(update_fields=["status", "succeeded_at", "updated_at"])
            return payment

    if failure is not None:
        raise failure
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
        raise InboundPaymentError("Payment not found for external id.") from exc
    return mark_payment_succeeded(payment=payment)
