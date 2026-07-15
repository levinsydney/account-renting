"""API v1 URL routes.

Domain apps mount their routes here as tickets land.
"""

from django.urls import include, path

from common.views import HealthView

urlpatterns = [
    path("health/", HealthView.as_view(), name="api-health"),
    path("", include("apps.users.api.urls")),
    path("", include("apps.catalog.api.urls")),
    path("", include("apps.listings.api.urls")),
    path("", include("apps.orders.api.urls")),
    path("", include("apps.payments.api.urls")),
]
