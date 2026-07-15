"""Create payment for a pending order via configured gateway."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.orders.models import Order
from apps.payments.gateways import CreatePaymentRequest, get_payment_gateway
from apps.payments.models import Payment


class PaymentCheckoutError(Exception):
    def __init__(self, message: str, *, forbidden: bool = False) -> None:
        self.message = message
        self.forbidden = forbidden
        super().__init__(message)


@transaction.atomic
def create_order_payment(*, order: Order, buyer: AbstractBaseUser) -> Payment:
    order = Order.objects.select_for_update().get(pk=order.pk)

    if order.buyer_id != buyer.pk:
        raise PaymentCheckoutError("Only the buyer can pay for this order.", forbidden=True)
    if order.status != Order.Status.PENDING:
        raise PaymentCheckoutError("Only pending orders can start payment.")

    # Reuse open created payment if present
    existing = (
        Payment.objects.select_for_update()
        .filter(order=order, status=Payment.Status.CREATED)
        .order_by("-created_at")
        .first()
    )
    if existing is not None:
        return existing

    amount = order.rent + order.deposit
    if amount <= 0:
        raise PaymentCheckoutError("Order amount must be positive.")

    gateway = get_payment_gateway()
    result = gateway.create_payment(
        CreatePaymentRequest(
            order_id=str(order.pk),
            amount=Decimal(amount),
            description=f"Order #{order.pk} rent+deposit",
            metadata={"order_id": order.pk},
        )
    )
    if result.status == "failed":
        raise PaymentCheckoutError(
            result.client_payload.get("error", "Gateway failed to create payment.")
        )

    return Payment.objects.create(
        order=order,
        provider=result.provider,
        amount=amount,
        currency="CNY",
        status=Payment.Status.CREATED,
        external_id=result.external_id,
        client_payload=result.client_payload,
    )
