"""Order Admin (view + force-cancel in later ticket)."""

from django.contrib import admin

from apps.orders.models import Order


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "listing",
        "buyer",
        "seller",
        "status",
        "rent",
        "deposit",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("buyer__username", "seller__username", "listing__title")
    readonly_fields = (
        "listing",
        "buyer",
        "seller",
        "rent",
        "deposit",
        "rental_days",
        "paid_at",
        "ends_at",
        "buyer_confirmed_at",
        "seller_confirmed_at",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("listing", "buyer", "seller")
