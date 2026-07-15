"""Payment URL routes."""

from django.urls import path

from apps.payments.api.views import (
    FakePaymentWebhookView,
    OrderPaymentCreateView,
    PaymentDetailView,
)

urlpatterns = [
    path(
        "orders/<int:order_id>/payments/",
        OrderPaymentCreateView.as_view(),
        name="order-payment-create",
    ),
    path("payments/<int:pk>/", PaymentDetailView.as_view(), name="payment-detail"),
    path(
        "payments/fake/webhook/",
        FakePaymentWebhookView.as_view(),
        name="payment-fake-webhook",
    ),
]
