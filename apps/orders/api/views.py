"""Order HTTP adapters."""

import logging

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.listings.models import Listing
from apps.orders.api.serializers import OrderCreateSerializer, OrderSerializer
from apps.orders.login_qr import attach_login_qr
from apps.orders.selectors import order_for_participant, orders_for_participant
from apps.orders.services import place_order
from apps.payments.services import simulate_pay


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
        order = place_order(buyer=request.user, listing=listing)
        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class OrderMineView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        role = request.query_params.get("role")
        if role is not None and role not in ("buyer", "seller"):
            raise ValidationError({"role": "Must be 'buyer', 'seller', or omitted."})
        qs = orders_for_participant(request.user, role=role)
        return Response(
            OrderSerializer(qs, many=True, context={"request": request}).data
        )


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        # Check-on-read timer (Phase A; also run manage.py complete_expired_orders)
        order = order.complete()
        return Response(
            OrderSerializer(order, context={"request": request}).data
        )


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        order = order.cancel(request.user)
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
        order = simulate_pay(order=order, actor=request.user)
        return Response(OrderSerializer(order).data)


class OrderConfirmLoginView(APIView):
    """Buyer or seller confirms login after seller ack; both required for asset_verification."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        # Participant-only; strangers get 404 via selector
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        order = order.confirm_login(request.user)
        return Response(OrderSerializer(order, context={"request": request}).data)


class OrderAcknowledgeView(APIView):
    """Seller acknowledges a paid order: paid -> login_pushed."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        order = order.acknowledge_seller(request.user)
        return Response(OrderSerializer(order, context={"request": request}).data)


class OrderLoginQrView(APIView):
    """Buyer uploads login QR image. Multipart adapter only."""

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()

        qr = attach_login_qr(
            order=order,
            actor=request.user,
            image=request.FILES.get("image"),
        )
        return Response(
            {"id": qr.id, "image_url": request.build_absolute_uri(qr.image.url)},
            status=status.HTTP_201_CREATED,
        )


class OrderReportAssetMismatchView(APIView):
    """Buyer reports account mismatch during asset verification."""

    permission_classes = [IsAuthenticated]

    def post(self, request: Request, pk: int) -> Response:
        order = order_for_participant(request.user, pk)
        if order is None:
            raise NotFound()
        order = order.report_asset_mismatch(request.user)
        return Response(OrderSerializer(order, context={"request": request}).data)
