"""Payment HTTP adapters."""

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.orders.models import Order
from apps.orders.selectors import order_for_participant
from apps.payments.api.serializers import FakeWebhookSerializer, PaymentSerializer
from apps.payments.models import Payment
from apps.payments.services.checkout import PaymentCheckoutError, create_order_payment
from apps.payments.gateways.alipay import alipay_is_configured
from apps.payments.gateways.wechat import wechat_is_configured
from apps.payments.services.settle import (
    PaymentSettleError,
    mark_payment_succeeded,
    mark_payment_succeeded_by_external_id,
)


class OrderPaymentCreateView(APIView):
    """POST /orders/{id}/payments/ — start checkout (buyer, pending order)."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, order_id: int) -> Response:
        order = order_for_participant(request.user, order_id)
        if order is None:
            raise NotFound()
        try:
            payment = create_order_payment(order=order, buyer=request.user)
        except PaymentCheckoutError as exc:
            if exc.forbidden:
                raise PermissionDenied(exc.message) from exc
            raise ValidationError({"detail": [exc.message]}) from exc
        return Response(PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request, pk: int) -> Response:
        try:
            payment = Payment.objects.select_related("order").get(pk=pk)
        except Payment.DoesNotExist as exc:
            raise NotFound() from exc
        if (
            payment.order.buyer_id != request.user.pk
            and payment.order.seller_id != request.user.pk
        ):
            raise NotFound()
        return Response(PaymentSerializer(payment).data)


class FakePaymentWebhookView(APIView):
    """Dev/stub webhook: mark Fake payment succeeded.

    When DEBUG is False, requires header X-Fake-Payment-Secret matching settings.
    """

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        # If a secret is configured, require it. Empty secret = open stub (dev/tests).
        expected = getattr(settings, "FAKE_PAYMENT_WEBHOOK_SECRET", "") or ""
        if expected:
            got = request.headers.get("X-Fake-Payment-Secret", "")
            if got != expected:
                raise PermissionDenied("Invalid or missing fake webhook secret.")

        serializer = FakeWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            if data.get("payment_id"):
                payment = Payment.objects.get(pk=data["payment_id"])
                payment = mark_payment_succeeded(payment=payment)
            else:
                payment = mark_payment_succeeded_by_external_id(
                    provider="fake",
                    external_id=data["external_id"],
                )
        except Payment.DoesNotExist as exc:
            raise NotFound("Payment not found.") from exc
        except PaymentSettleError as exc:
            raise ValidationError({"detail": [exc.message]}) from exc

        return Response(PaymentSerializer(payment).data)


class WeChatPayNotifyView(APIView):
    """WeChat Pay notify stub — not configured until live adapter exists."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        if not wechat_is_configured():
            return Response(
                {
                    "code": "NOT_CONFIGURED",
                    "message": "WeChat Pay credentials are not set; notify ignored.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {
                "code": "NOT_IMPLEMENTED",
                "message": "WeChat Pay notify handler is a placeholder.",
            },
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )


class AlipayNotifyView(APIView):
    """Alipay notify stub — not configured until live adapter exists."""

    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request: Request) -> Response:
        if not alipay_is_configured():
            return Response(
                {
                    "code": "NOT_CONFIGURED",
                    "message": "Alipay credentials are not set; notify ignored.",
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(
            {
                "code": "NOT_IMPLEMENTED",
                "message": "Alipay notify handler is a placeholder.",
            },
            status=status.HTTP_501_NOT_IMPLEMENTED,
        )
