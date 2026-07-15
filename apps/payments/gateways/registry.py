"""Resolve the active PaymentGateway from Django settings."""

from __future__ import annotations

from functools import lru_cache

from django.conf import settings

from apps.payments.gateways.alipay import AlipayGateway
from apps.payments.gateways.base import PaymentGateway, PaymentGatewayError
from apps.payments.gateways.fake import FakePaymentGateway
from apps.payments.gateways.wechat import WeChatPayGateway

_KNOWN = {
    "fake": FakePaymentGateway,
    "wechat": WeChatPayGateway,
    "alipay": AlipayGateway,
}


@lru_cache(maxsize=1)
def get_payment_gateway() -> PaymentGateway:
    """Return the configured gateway instance (default: fake)."""
    name = getattr(settings, "PAYMENT_GATEWAY", "fake").lower().strip()
    try:
        cls = _KNOWN[name]
    except KeyError as exc:
        raise PaymentGatewayError(
            f"Unknown PAYMENT_GATEWAY={name!r}. Known: {sorted(_KNOWN)}"
        ) from exc
    return cls()


def reset_payment_gateway_cache() -> None:
    """Test helper — clear lru_cache after settings override."""
    get_payment_gateway.cache_clear()
