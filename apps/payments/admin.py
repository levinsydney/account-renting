"""Payment Admin."""

from django.contrib import admin

from apps.payments.models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "order",
        "provider",
        "amount",
        "status",
        "external_id",
        "created_at",
    )
    list_filter = ("status", "provider")
    search_fields = ("external_id", "order__id")
    readonly_fields = (
        "order",
        "provider",
        "amount",
        "currency",
        "status",
        "external_id",
        "client_payload",
        "created_at",
        "updated_at",
        "succeeded_at",
    )
