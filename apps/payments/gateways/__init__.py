"""Payment gateway adapters (Fake default; WeChat/Alipay placeholders)."""

from apps.payments.gateways.alipay import AlipayGateway
from apps.payments.gateways.base import (
    CreatePaymentRequest,
    CreatePaymentResult,
    PaymentGateway,
    PaymentGatewayError,
    RefundRequest,
    RefundResult,
)
from apps.payments.gateways.fake import FakePaymentGateway
from apps.payments.gateways.registry import get_payment_gateway
from apps.payments.gateways.wechat import WeChatPayGateway

__all__ = [
    "AlipayGateway",
    "CreatePaymentRequest",
    "CreatePaymentResult",
    "FakePaymentGateway",
    "PaymentGateway",
    "PaymentGatewayError",
    "RefundRequest",
    "RefundResult",
    "WeChatPayGateway",
    "get_payment_gateway",
]
