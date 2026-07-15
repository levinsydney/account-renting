"""Order HTTP adapters."""

import logging

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.listings.models import Listing
from apps.orders.api.serializers import OrderCreateSerializer, OrderSerializer
from apps.orders.selectors import order_for_participant, orders_for_participant
from apps.orders.services.cancel import OrderCancelError, cancel_pending_order
from apps.orders.services.complete import complete_order_if_due
from apps.orders.services.confirm_login import OrderConfirmLoginError, confirm_login
from apps.orders.services.place import OrderValidationError, place_order
from apps.payments.services.legacy_pay import OrderPayError, simulate_pay

logger = logging.getLogger(__name__)


class OrderListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        listing_id = serializer.validated_data["listing_id"]
        try:
            listing = Listing.objects.get(pk=listing_id)
        except Listing.DoesNotExist as exc:
            raise ValidationError({"listing_id": "Listing not found."}) from exc
        try:
            order = place_order(buyer=request.user, listing=listing)
        except OrderValidationError as exc:
            field = exc.field or "non_field_errors"
            raise ValidationError({field: [exc.message]}) from exc
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderMineView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        role = request.query_params.get("role")
        if role is not None and role not in ("buyer", "seller"):
            raise ValidationError({"role": "Must be 'buyer', 'seller', or omitted."})
        qs = orders_for_participant(request.user, role=role)
        return Response(OrderSerializer(qs, many=True).data)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        # Check-on-read timer (Phase A; also run manage.py complete_expired_orders)
        order = complete_order_if_due(order=order)
        return Response(OrderSerializer(order).data)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        try:
            order = cancel_pending_order(order=order, actor=request.user)
        except OrderCancelError as exc:
            if exc.forbidden:
                raise PermissionDenied(exc.message) from exc
            raise ValidationError({"detail": exc.message}) from exc
        return Response(OrderSerializer(order).data)


class OrderPayView(APIView):
    """Deprecated one-shot pay (create Fake payment + succeed).

    Disabled unless ALLOW_LEGACY_ONE_SHOT_PAY is True.
    Prefer POST /orders/{id}/payments/ then POST /payments/fake/webhook/.
    """

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        if not getattr(settings, "ALLOW_LEGACY_ONE_SHOT_PAY", False):
            raise NotFound(
                "Legacy one-shot pay is disabled. "
                "Use POST /api/v1/orders/{id}/payments/ then fake webhook."
            )
        logger.warning(
            "Deprecated one-shot pay used for order_id=%s; migrate to payments/ + webhook",
            pk,
        )
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        try:
            order = simulate_pay(order=order, actor=request.user)
        except OrderPayError as exc:
            if exc.forbidden:
                raise PermissionDenied(exc.message) from exc
            raise ValidationError({"detail": exc.message}) from exc
        return Response(OrderSerializer(order).data)


class OrderConfirmLoginView(APIView):
    """Buyer or seller confirms login after paid; both required for active."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        # Participant-only; strangers get 404 via selector
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        try:
            order = confirm_login(order=order, actor=request.user)
        except OrderConfirmLoginError as exc:
            if exc.forbidden:
                raise PermissionDenied(exc.message) from exc
            raise ValidationError({"detail": [exc.message]}) from exc
        return Response(OrderSerializer(order).data)
