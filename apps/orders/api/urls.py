"""Order URL routes."""

from django.urls import path

from apps.orders.api.views import (
    OrderAcknowledgeView,
    OrderCancelView,
    OrderConfirmLoginView,
    OrderDetailView,
    OrderListCreateView,
    OrderLoginQrView,
    OrderMineView,
    OrderPayView,
    OrderReportAssetMismatchView,
)

urlpatterns = [
    path("orders/", OrderListCreateView.as_view(), name="order-list-create"),
    path("orders/mine/", OrderMineView.as_view(), name="order-mine"),
    path("orders/<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:pk>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<int:pk>/pay/", OrderPayView.as_view(), name="order-pay"),
    path(
        "orders/<int:pk>/acknowledge/",
        OrderAcknowledgeView.as_view(),
        name="order-acknowledge",
    ),
    path(
        "orders/<int:pk>/confirm-login/",
        OrderConfirmLoginView.as_view(),
        name="order-confirm-login",
    ),
    path(
        "orders/<int:pk>/login-qr/",
        OrderLoginQrView.as_view(),
        name="order-login-qr",
    ),
    path(
        "orders/<int:pk>/report-asset-mismatch/",
        OrderReportAssetMismatchView.as_view(),
        name="order-report-asset-mismatch",
    ),
]
