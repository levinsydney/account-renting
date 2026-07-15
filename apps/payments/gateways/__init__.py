"""Payment gateway adapters (Fake default; WeChat/Alipay later)."""

from apps.payments.gateways.base import (
    CreatePaymentRequest,
    CreatePaymentResult,
    PaymentGateway,
    RefundRequest,
    RefundResult,
)
from apps.payments.gateways.registry import get_payment_gateway

__all__ = [
    "CreatePaymentRequest",
    "CreatePaymentResult",
    "PaymentGateway",
    "RefundRequest",
    "RefundResult",
    "get_payment_gateway",
]
