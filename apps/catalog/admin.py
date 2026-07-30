"""Manager CRUD for catalog data."""

from django.contrib import admin

from apps.catalog.models import Game, Offering, ServiceType


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    fields = (
        "name",
        "slug",
        "is_active",
        "attributes",
        "listing_schema",
        "created_at",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(ServiceType)
class ServiceTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}
    fields = (
        "name",
        "code",
        "is_active",
        "attributes",
        "listing_schema",
        "created_at",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")


@admin.register(Offering)
class OfferingAdmin(admin.ModelAdmin):
    list_display = (
        "game",
        "service_type",
        "is_active",
        "commission_rate",
        "handling_fee_rate",
        "updated_at",
    )
    list_filter = ("is_active", "service_type", "game")
    search_fields = ("game__name", "service_type__code", "notes")
    autocomplete_fields = ("game", "service_type")
    fields = (
        "game",
        "service_type",
        "is_active",
        "notes",
        "commission_rate",
        "handling_fee_rate",
        "listing_schema_override",
        "created_at",
        "updated_at",
    )
    readonly_fields = ("created_at", "updated_at")

