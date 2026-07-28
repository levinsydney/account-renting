"""Order Admin: view + Manager force-cancel."""

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.orders.errors import OrderForceCancelError
from apps.orders.models import Order
from apps.orders.services import force_cancel_order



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
        "ends_at",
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
        "status",
        "paid_at",
        "ends_at",
        "buyer_confirmed_at",
        "seller_confirmed_at",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("listing", "buyer", "seller")
    actions = ("force_cancel_selected",)

    @admin.action(description="Force-cancel selected (paid/active) and free listing")
    def force_cancel_selected(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        ok = 0
        for order in queryset:
            try:
                force_cancel_order(order=order)
                ok += 1
            except OrderForceCancelError as exc:
                self.message_user(
                    request,
                    f"#{order.pk}: {exc.message}",
                    level=messages.ERROR,
                )
        if ok:
            self.message_user(
                request,
                f"Force-cancelled {ok} order(s).",
                level=messages.SUCCESS,
            )
