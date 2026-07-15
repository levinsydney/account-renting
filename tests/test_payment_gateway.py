"""Payment gateway interface + Fake adapter (Phase B ticket 01)."""

from decimal import Decimal

import pytest
from django.test import override_settings

from apps.payments.gateways.base import (
    CreatePaymentRequest,
    PaymentGateway,
    PaymentGatewayError,
    RefundRequest,
)
from apps.payments.gateways.fake import FakePaymentGateway
from apps.payments.gateways.registry import get_payment_gateway, reset_payment_gateway_cache


@pytest.fixture(autouse=True)
def _clear_gateway_cache():
    reset_payment_gateway_cache()
    yield
    reset_payment_gateway_cache()


def test_fake_is_payment_gateway_protocol() -> None:
    gw = FakePaymentGateway()
    assert isinstance(gw, PaymentGateway)
    assert gw.name == "fake"


def test_fake_create_payment_success() -> None:
    gw = FakePaymentGateway()
    result = gw.create_payment(
        CreatePaymentRequest(
            order_id="42",
            amount=Decimal("30.00"),
            description="rent+deposit",
        )
    )
    assert result.status == "created"
    assert result.provider == "fake"
    assert result.external_id.startswith("fake_pay_")
    assert result.client_payload["order_id"] == "42"
    assert result.client_payload["amount"] == "30.00"


def test_fake_create_payment_rejects_non_positive_amount() -> None:
    gw = FakePaymentGateway()
    result = gw.create_payment(
        CreatePaymentRequest(order_id="1", amount=Decimal("0"))
    )
    assert result.status == "failed"


def test_fake_refund_succeeds_for_known_charge() -> None:
    gw = FakePaymentGateway()
    created = gw.create_payment(
        CreatePaymentRequest(order_id="7", amount=Decimal("30.00"))
    )
    refund = gw.refund(
        RefundRequest(
            external_payment_id=created.external_id,
            amount=Decimal("30.00"),
            reason="test",
        )
    )
    assert refund.status == "succeeded"
    assert refund.external_refund_id.startswith("fake_rf_")
    assert refund.provider == "fake"


def test_fake_refund_fails_when_amount_exceeds_charge() -> None:
    gw = FakePaymentGateway()
    created = gw.create_payment(
        CreatePaymentRequest(order_id="7", amount=Decimal("10.00"))
    )
    refund = gw.refund(
        RefundRequest(
            external_payment_id=created.external_id,
            amount=Decimal("99.00"),
        )
    )
    assert refund.status == "failed"


@override_settings(PAYMENT_GATEWAY="fake")
def test_registry_returns_fake_by_default() -> None:
    gw = get_payment_gateway()
    assert gw.name == "fake"
    assert isinstance(gw, FakePaymentGateway)


@override_settings(PAYMENT_GATEWAY="unknown_provider")
def test_registry_rejects_unknown_provider() -> None:
    with pytest.raises(PaymentGatewayError, match="Unknown PAYMENT_GATEWAY"):
        get_payment_gateway()
