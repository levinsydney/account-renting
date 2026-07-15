"""WeChat / Alipay placeholder gateways (Phase B ticket 07)."""

from decimal import Decimal

import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.payments.gateways.alipay import AlipayGateway
from apps.payments.gateways.base import (
    CreatePaymentRequest,
    PaymentGatewayError,
    RefundRequest,
)
from apps.payments.gateways.registry import get_payment_gateway, reset_payment_gateway_cache
from apps.payments.gateways.wechat import WeChatPayGateway


@pytest.fixture(autouse=True)
def _clear_gateway_cache():
    reset_payment_gateway_cache()
    yield
    reset_payment_gateway_cache()


def test_wechat_create_not_configured() -> None:
    gw = WeChatPayGateway()
    with pytest.raises(PaymentGatewayError, match="not configured"):
        gw.create_payment(
            CreatePaymentRequest(order_id="1", amount=Decimal("10.00"))
        )


def test_wechat_refund_not_configured() -> None:
    gw = WeChatPayGateway()
    with pytest.raises(PaymentGatewayError, match="not configured"):
        gw.refund(
            RefundRequest(external_payment_id="x", amount=Decimal("10.00"))
        )


def test_alipay_create_not_configured() -> None:
    gw = AlipayGateway()
    with pytest.raises(PaymentGatewayError, match="not configured"):
        gw.create_payment(
            CreatePaymentRequest(order_id="1", amount=Decimal("10.00"))
        )


@override_settings(
    WECHAT_PAY_APP_ID="wx_app",
    WECHAT_PAY_MCH_ID="mch",
    WECHAT_PAY_API_KEY="key",
)
def test_wechat_configured_but_not_implemented() -> None:
    gw = WeChatPayGateway()
    with pytest.raises(PaymentGatewayError, match="placeholder"):
        gw.create_payment(
            CreatePaymentRequest(order_id="1", amount=Decimal("10.00"))
        )


@override_settings(PAYMENT_GATEWAY="wechat")
def test_registry_selects_wechat() -> None:
    assert get_payment_gateway().name == "wechat"


@override_settings(PAYMENT_GATEWAY="alipay")
def test_registry_selects_alipay() -> None:
    assert get_payment_gateway().name == "alipay"


@pytest.mark.django_db
def test_wechat_notify_not_configured() -> None:
    client = APIClient()
    response = client.post(reverse("payment-wechat-notify"), {}, format="json")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["code"] == "NOT_CONFIGURED"


@pytest.mark.django_db
def test_alipay_notify_not_configured() -> None:
    client = APIClient()
    response = client.post(reverse("payment-alipay-notify"), {}, format="json")
    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert response.json()["code"] == "NOT_CONFIGURED"
