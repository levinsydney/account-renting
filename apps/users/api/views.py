"""Auth and current-user HTTP adapters."""

from django.conf import settings
from rest_framework import status
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.api.serializers import (
    PersonalSummarySerializer,
    RegisterSerializer,
    UserSerializer,
)
from apps.users.services.personal_summary import get_personal_summary
from apps.users.services.registration import register_user


class RegisterView(APIView):
    """Username/password self-register — **dev/test identity shim only**.

    Product auth is SMS / WeChat (placeholders). Disable via
    ``ALLOW_OPEN_REGISTRATION=False`` (beta/production default).
    """

    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        if not getattr(settings, "ALLOW_OPEN_REGISTRATION", False):
            raise PermissionDenied(
                "Open registration is disabled. "
                "Create users via Django Admin or createsuperuser "
                "(password register is a dev/test identity shim; "
                "product login is SMS / WeChat)."
            )
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_user(
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)


class PersonalSummaryView(APIView):
    """我的 — counts for the authenticated user only (not /dashboard/)."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        summary = get_personal_summary(user=request.user)
        data = PersonalSummarySerializer(
            {
                "active_listings_count": summary.active_listings_count,
                "open_orders_as_buyer": summary.open_orders_as_buyer,
                "open_orders_as_seller": summary.open_orders_as_seller,
                "balance": summary.balance,
            }
        ).data
        return Response(data)
