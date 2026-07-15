"""Order URL routes."""

from django.urls import path

from apps.orders.api.views import (
    OrderCancelView,
    OrderConfirmLoginView,
    OrderDetailView,
    OrderListCreateView,
    OrderMineView,
    OrderPayView,
)

urlpatterns = [
    path("orders/", OrderListCreateView.as_view(), name="order-list-create"),
    path("orders/mine/", OrderMineView.as_view(), name="order-mine"),
    path("orders/<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
    path("orders/<int:pk>/cancel/", OrderCancelView.as_view(), name="order-cancel"),
    path("orders/<int:pk>/pay/", OrderPayView.as_view(), name="order-pay"),
    path(
        "orders/<int:pk>/confirm-login/",
        OrderConfirmLoginView.as_view(),
        name="order-confirm-login",
    ),
]
