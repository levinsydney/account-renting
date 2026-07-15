"""WeChat Pay H5 placeholder — no live API until credentials are configured."""

from __future__ import annotations

from django.conf import settings

from apps.payments.gateways.base import (
    CreatePaymentRequest,
    CreatePaymentResult,
    PaymentGatewayError,
    RefundRequest,
    RefundResult,
)


def wechat_is_configured() -> bool:
    return bool(
        getattr(settings, "WECHAT_PAY_MCH_ID", "")
        and getattr(settings, "WECHAT_PAY_API_KEY", "")
        and getattr(settings, "WECHAT_PAY_APP_ID", "")
    )


class WeChatPayGateway:
    """Skeleton for production WeChat Pay H5 integration."""

    name = "wechat"

    def create_payment(self, request: CreatePaymentRequest) -> CreatePaymentResult:
        if not wechat_is_configured():
            raise PaymentGatewayError(
                "WeChat Pay is not configured. Set WECHAT_PAY_APP_ID, "
                "WECHAT_PAY_MCH_ID, WECHAT_PAY_API_KEY (and cert paths when implementing). "
                "Use PAYMENT_GATEWAY=fake for local development."
            )
        # Production: call WeChat unified order / H5 prepay APIs here.
        raise PaymentGatewayError(
            "WeChat Pay adapter is a placeholder; live create_payment not implemented yet."
        )

    def refund(self, request: RefundRequest) -> RefundResult:
        if not wechat_is_configured():
            raise PaymentGatewayError(
                "WeChat Pay is not configured. Cannot refund via WeChat."
            )
        raise PaymentGatewayError(
            "WeChat Pay adapter is a placeholder; live refund not implemented yet."
        )
