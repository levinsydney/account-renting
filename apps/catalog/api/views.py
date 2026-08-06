"""Catalog list endpoints (public read of active rows)."""

from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.api.serializers import (
    GameSerializer,
    OfferingSerializer,
    ServiceTypeSerializer,
)
from apps.catalog.selectors import (
    active_games,
    active_offerings,
    active_service_types,
    games_for_service_type,
)
from apps.catalog.errors import CatalogValidationError
from apps.catalog.services.publish_schema import effective_listing_schema
from apps.catalog.services.resolve_offering import resolve_active_offering


class GameListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = GameSerializer

    def get_queryset(self):
        # Optional hall filter: ?service_type=account_rental
        code = self.request.query_params.get("service_type")
        if code:
            return games_for_service_type(code)
        return active_games()


class ServiceTypeListView(ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = ServiceTypeSerializer

    def get_queryset(self):
        return active_service_types()


class OfferingListView(ListAPIView):
    """Manager/debug matrix read — sellers should use games?service_type= + publish-schema."""

    permission_classes = [AllowAny]
    serializer_class = OfferingSerializer

    def get_queryset(self):
        return active_offerings()


class PublishSchemaView(APIView):
    """Effective publish field schema for hall + game (same merge as create_listing)."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        game_id = request.query_params.get("game_id")
        service_type = request.query_params.get("service_type") or "account_rental"
        if not game_id:
            raise ValidationError({"game_id": "This field is required."})
        try:
            game_pk = int(game_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError({"game_id": "Must be an integer."}) from exc
        try:
            offering = resolve_active_offering(
                game_id=game_pk, service_type=service_type
            )
        except CatalogValidationError as exc:
            # 404 for missing/inactive pair so clients do not render a fake form
            raise NotFound(detail=exc.message) from exc
        schema = effective_listing_schema(offering)
        return Response(
            {
                "game_id": offering.game_id,
                "service_type": offering.service_type.code,
                "fields": schema,
            }
        )

