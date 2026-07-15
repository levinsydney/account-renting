"""Payment + Disbursement Admin (Manager queue)."""

from django.contrib import admin

from apps.payments.models import Disbursement, Payment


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


@admin.register(Disbursement)
class DisbursementAdmin(admin.ModelAdmin):
    """Manager approval queue — execute actions land in ticket 06."""

    list_display = (
        "id",
        "type",
        "state",
        "amount",
        "user",
        "order",
        "created_at",
    )
    list_filter = ("state", "type")
    search_fields = ("user__username", "order__id", "notes")
    readonly_fields = (
        "order",
        "payment",
        "user",
        "type",
        "amount",
        "currency",
        "state",
        "notes",
        "rejection_reason",
        "external_refund_id",
        "created_at",
        "updated_at",
        "approved_at",
        "executed_at",
    )
    ordering = ("state", "-created_at")
