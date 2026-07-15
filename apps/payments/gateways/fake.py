"""Fake gateway for local/dev/private-beta until WeChat/Alipay are configured."""

from __future__ import annotations

import uuid
from decimal import Decimal

from apps.payments.gateways.base import (
    CreatePaymentRequest,
    CreatePaymentResult,
    RefundRequest,
    RefundResult,
)


class FakePaymentGateway:
    """In-process stub: issues fake external ids; refunds always succeed."""

    name = "fake"

    def __init__(self) -> None:
        # external_payment_id -> amount charged (for simple refund checks)
        self._charges: dict[str, Decimal] = {}
        self._refunds: list[dict] = []

    def create_payment(self, request: CreatePaymentRequest) -> CreatePaymentResult:
        if request.amount <= 0:
            return CreatePaymentResult(
                provider=self.name,
                external_id="",
                client_payload={"error": "amount must be positive"},
                status="failed",
            )
        external_id = f"fake_pay_{uuid.uuid4().hex[:16]}"
        self._charges[external_id] = request.amount
        return CreatePaymentResult(
            provider=self.name,
            external_id=external_id,
            client_payload={
                "provider": self.name,
                "external_id": external_id,
                "order_id": request.order_id,
                "amount": str(request.amount),
                "currency": request.currency,
                "instructions": "Call fake webhook/simulate endpoint to mark paid (ticket 02).",
            },
            status="created",
        )

    def refund(self, request: RefundRequest) -> RefundResult:
        charged = self._charges.get(request.external_payment_id)
        if charged is None:
            # Still succeed with a fake id so Manager flows can run before persistence lands;
            # ticket 02+ will pass known external ids from Payment rows.
            charged = request.amount
        if request.amount <= 0 or request.amount > charged:
            return RefundResult(
                external_refund_id="",
                status="failed",
                provider=self.name,
            )
        refund_id = f"fake_rf_{uuid.uuid4().hex[:16]}"
        self._refunds.append(
            {
                "external_refund_id": refund_id,
                "external_payment_id": request.external_payment_id,
                "amount": request.amount,
                "reason": request.reason,
            }
        )
        return RefundResult(
            external_refund_id=refund_id,
            status="succeeded",
            provider=self.name,
        )
