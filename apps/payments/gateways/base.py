"""Payment gateway port — no provider SDKs here."""

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True)
class CreatePaymentRequest:
    """Inbound create-charge request (order not imported — keep gateway free of domain ORM)."""

    order_id: str
    amount: Decimal
    currency: str = "CNY"
    description: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class CreatePaymentResult:
    provider: str
    external_id: str
    client_payload: dict[str, Any]
    status: str = "created"  # created | failed


@dataclass(frozen=True)
class RefundRequest:
    external_payment_id: str
    amount: Decimal
    reason: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RefundResult:
    external_refund_id: str
    status: str  # succeeded | failed | pending
    provider: str


class PaymentGatewayError(Exception):
    """Provider-level failure (not configured, network, etc.)."""


@runtime_checkable
class PaymentGateway(Protocol):
    """Pluggable payment provider."""

    @property
    def name(self) -> str: ...

    def create_payment(self, request: CreatePaymentRequest) -> CreatePaymentResult: ...

    def refund(self, request: RefundRequest) -> RefundResult: ...
