"""Manager CRUD for catalog data."""

from django.contrib import admin

from apps.catalog.models import AttributeDefinition, Game, Offering, ServiceType


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(ServiceType)
class ServiceTypeAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "is_active", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "code")
    prepopulated_fields = {"code": ("name",)}


@admin.register(Offering)
class OfferingAdmin(admin.ModelAdmin):
    list_display = ("game", "service_type", "is_active", "updated_at")
    list_filter = ("is_active", "service_type", "game")
    search_fields = ("game__name", "service_type__code", "notes")
    autocomplete_fields = ("game", "service_type")


@admin.register(AttributeDefinition)
class AttributeDefinitionAdmin(admin.ModelAdmin):
    list_display = (
        "label",
        "scope",
        "game",
        "service_type",
        "value_type",
        "is_required",
        "is_active",
        "updated_at",
    )
    list_filter = ("scope", "value_type", "is_active", "game", "service_type")
    search_fields = ("key", "label", "game__name", "service_type__code")
    autocomplete_fields = ("game", "service_type")
    prepopulated_fields = {"key": ("label",)}
