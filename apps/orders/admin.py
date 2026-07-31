"""Order Admin: view + Manager force-cancel with reason."""

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import path

from apps.orders.errors import OrderForceCancelError, OrderTransitionError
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
    actions = ("force_cancel_selected", "start_rental_selected")

    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                "force-cancel-with-reason/",
                self.admin_site.admin_view(self.force_cancel_with_reason_view),
                name="orders_order_force_cancel_with_reason",
            ),
        ]
        return custom + urls

    @admin.action(description="Force-cancel selected (post-payment) with reason")
    def force_cancel_selected(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> HttpResponse | None:
        selected = queryset.values_list("pk", flat=True)
        if not selected:
            self.message_user(request, "No orders selected.", level=messages.WARNING)
            return None
        # Intermediate page: redirect to custom view with selected IDs
        from django.http import HttpResponseRedirect
        import urllib.parse
        qs = urllib.parse.urlencode([("ids", str(pk)) for pk in selected])
        return HttpResponseRedirect(f"../force-cancel-with-reason/?{qs}")

    @admin.action(description="Start rental (asset_verification → active_rental)")
    def start_rental_selected(
        self, request: HttpRequest, queryset: QuerySet[Order]
    ) -> None:
        """Manager manual promote after asset verification window."""
        ok = 0
        for order in queryset:
            try:
                order.start_rental()
                ok += 1
            except OrderTransitionError as exc:
                self.message_user(
                    request,
                    f"#{order.pk}: {exc.message}",
                    level=messages.ERROR,
                )
        if ok:
            self.message_user(
                request,
                f"Started rental for {ok} order(s).",
                level=messages.SUCCESS,
            )

    def force_cancel_with_reason_view(self, request: HttpRequest) -> HttpResponse:
        ids = request.GET.getlist("ids") or request.POST.getlist("ids")
        orders = Order.objects.filter(pk__in=ids)

        if request.method == "POST":
            reason = request.POST.get("reason", "")
            ok = 0
            for order in orders:
                try:
                    order.force_cancel(reason)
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
                    f"Force-cancelled {ok} order(s) with reason '{reason}'.",
                    level=messages.SUCCESS,
                )
            from django.http import HttpResponseRedirect
            return HttpResponseRedirect("../../")

        # Show intermediate form
        reason_choices = [
            (r.value, r.label) for r in Order.ForceCancelReason if r != Order.ForceCancelReason.OTHER
        ]
        context = {
            **self.admin_site.each_context(request),
            "title": "Force-cancel orders with reason",
            "orders": orders,
            "reason_choices": reason_choices,
            "opts": Order._meta,
        }
        return render(request, "admin/orders/order/force_cancel_intermediate.html", context)
