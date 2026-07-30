"""Manager Admin: approve / reject listings."""

from django.contrib import admin, messages
from django.db.models import QuerySet
from django.http import HttpRequest

from apps.listings.models import Listing
from apps.listings.services.lifecycle import (
    ListingLifecycleError,
    approve_listing,
    reject_listing,
)


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "title",
        "seller",
        "status",
        "rent",
        "deposit",
        "rental_days",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("title", "seller__username", "description")
    readonly_fields = ("created_at", "updated_at", "attributes")
    raw_id_fields = ("seller", "offering")
    fields = (
        "seller",
        "offering",
        "title",
        "description",
        "rent",
        "deposit",
        "rental_days",
        "attributes",
        "status",
        "created_at",
        "updated_at",
    )
    actions = ("approve_selected", "reject_selected")

    @admin.action(description="Approve selected listings")
    def approve_selected(self, request: HttpRequest, queryset: QuerySet[Listing]) -> None:
        ok = 0
        for listing in queryset:
            try:
                approve_listing(listing=listing)
                ok += 1
            except ListingLifecycleError as exc:
                self.message_user(request, f"#{listing.pk}: {exc.message}", level=messages.ERROR)
        if ok:
            self.message_user(request, f"Approved {ok} listing(s).", level=messages.SUCCESS)

    @admin.action(description="Reject selected listings")
    def reject_selected(self, request: HttpRequest, queryset: QuerySet[Listing]) -> None:
        ok = 0
        for listing in queryset:
            try:
                reject_listing(listing=listing)
                ok += 1
            except ListingLifecycleError as exc:
                self.message_user(request, f"#{listing.pk}: {exc.message}", level=messages.ERROR)
        if ok:
            self.message_user(request, f"Rejected {ok} listing(s).", level=messages.SUCCESS)
