"""Payment + Disbursement Admin (Manager queue + approve/reject)."""

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.payments.models import Disbursement, Payment
from apps.payments.services.execute_disbursement import (
    DisbursementError,
    approve_and_execute_disbursement,
    reject_disbursement,
)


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
    """Manager approval queue: approve+execute or reject."""

    list_display = (
        "id",
        "type",
        "status",
        "amount",
        "user",
        "order",
        "created_at",
    )
    list_filter = ("status", "type")
    search_fields = ("user__username", "order__id", "notes")
    readonly_fields = (
        "order",
        "payment",
        "user",
        "type",
        "amount",
        "currency",
        "status",
        "notes",
        "rejection_reason",
        "external_refund_id",
        "created_at",
        "updated_at",
        "approved_at",
        "executed_at",
    )
    ordering = ("status", "-created_at")
    actions = ("approve_and_execute_selected", "reject_selected")

    @admin.action(description="Approve and execute selected disbursements")
    def approve_and_execute_selected(
        self, request: HttpRequest, queryset: QuerySet[Disbursement]
    ) -> None:
        ok = 0
        for d in queryset:
            try:
                approve_and_execute_disbursement(disbursement=d)
                ok += 1
            except DisbursementError as exc:
                self.message_user(
                    request,
                    f"#{d.pk}: {exc.message}",
                    level=messages.ERROR,
                )
        if ok:
            self.message_user(
                request,
                f"Executed {ok} disbursement(s).",
                level=messages.SUCCESS,
            )

    @admin.action(description="Reject selected pending disbursements")
    def reject_selected(
        self, request: HttpRequest, queryset: QuerySet[Disbursement]
    ) -> None:
        ok = 0
        for d in queryset:
            try:
                reject_disbursement(disbursement=d, reason="Rejected via Admin")
                ok += 1
            except DisbursementError as exc:
                self.message_user(
                    request,
                    f"#{d.pk}: {exc.message}",
                    level=messages.ERROR,
                )
        if ok:
            self.message_user(
                request,
                f"Rejected {ok} disbursement(s).",
                level=messages.SUCCESS,
            )
