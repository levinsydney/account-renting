"""Order Admin: view + Manager force-cancel."""

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.orders.errors import OrderForceCancelError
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
        "handling_fee_amount",
        "commission_amount",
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
        "commission_rate",
        "commission_amount",
        "handling_fee_rate",
        "handling_fee_amount",
        "status",
        "paid_at",
        "ends_at",
        "seller_acked_at",
        "buyer_confirmed_at",
        "seller_confirmed_at",
        "asset_verification_started_at",
        "login_deadline_at",
        "force_cancel_reason",
        "refunded_at",
        "created_at",
        "updated_at",
    )
    raw_id_fields = ("listing", "buyer", "seller")
    actions = ("force_cancel_selected",)

    @admin.action(description="Force-cancel selected (post-payment) and free listing")
    def force_cancel_selected(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        ok = 0
        for order in queryset:
            try:
                order.force_cancel()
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
