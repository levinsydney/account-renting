"""Alipay H5 placeholder — no live API until credentials are configured."""

from __future__ import annotations

from django.conf import settings

from apps.payments.gateways.base import (
    CreatePaymentRequest,
    CreatePaymentResult,
    PaymentGatewayError,
    RefundRequest,
    RefundResult,
)


def alipay_is_configured() -> bool:
    return bool(
        getattr(settings, "ALIPAY_APP_ID", "")
        and getattr(settings, "ALIPAY_APP_PRIVATE_KEY", "")
        and getattr(settings, "ALIPAY_PUBLIC_KEY", "")
    )


class AlipayGateway:
    """Skeleton for production Alipay H5 / fund auth integration."""

    name = "alipay"

    def create_payment(self, request: CreatePaymentRequest) -> CreatePaymentResult:
        if not alipay_is_configured():
            raise PaymentGatewayError(
                "Alipay is not configured. Set ALIPAY_APP_ID, ALIPAY_APP_PRIVATE_KEY, "
                "ALIPAY_PUBLIC_KEY. Use PAYMENT_GATEWAY=fake for local development."
            )
        raise PaymentGatewayError(
            "Alipay adapter is a placeholder; live create_payment not implemented yet."
        )

    def refund(self, request: RefundRequest) -> RefundResult:
        if not alipay_is_configured():
            raise PaymentGatewayError(
                "Alipay is not configured. Cannot refund via Alipay."
            )
        raise PaymentGatewayError(
            "Alipay adapter is a placeholder; live refund not implemented yet."
        )
