"""Catalog URL routes."""

from django.urls import path

from apps.catalog.api.views import (
    GameListView,
    OfferingListView,
    PublishSchemaView,
    ServiceTypeListView,
)

urlpatterns = [
    path("games/", GameListView.as_view(), name="game-list"),
    path("service-types/", ServiceTypeListView.as_view(), name="service-type-list"),
    path("offerings/", OfferingListView.as_view(), name="offering-list"),
    path("publish-schema/", PublishSchemaView.as_view(), name="publish-schema"),
]
