"""Catalog: games, service types, and offerings (data, not per-game packages)."""

from django.db import models

from common.models import TimeStampedModel


class Game(TimeStampedModel):
    """A playable title (e.g. 三角洲行动). Rows only — never a code package per game."""

    slug = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ServiceType(TimeStampedModel):
    """Kind of marketplace offering (e.g. account_rental)."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.name


class Offering(TimeStampedModel):
    """Game × ServiceType junction — which services a game exposes."""

    game = models.ForeignKey(Game, on_delete=models.PROTECT, related_name="offerings")
    service_type = models.ForeignKey(
        ServiceType,
        on_delete=models.PROTECT,
        related_name="offerings",
    )
    is_active = models.BooleanField(default=True)
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "service_type"],
                name="catalog_offering_unique_game_service",
            ),
        ]
        ordering = ["game__name", "service_type__code"]

    def __str__(self) -> str:
        return f"{self.game} × {self.service_type}"


class AttributeDefinition(TimeStampedModel):
    """Admin-defined attribute schema scoped to a Game or ServiceType.

    A Listing inherits definitions from both its game and its service type
    (the union). Values are stored on Listing as a JSONField.
    """

    class Scope(models.TextChoices):
        GAME = "game", "Per game"
        SERVICE_TYPE = "service_type", "Per service type"

    class ValueType(models.TextChoices):
        STRING = "string", "String"
        INTEGER = "integer", "Integer"
        DECIMAL = "decimal", "Decimal"
        BOOLEAN = "boolean", "Boolean"

    scope = models.CharField(max_length=16, choices=Scope.choices)
    game = models.ForeignKey(
        Game,
        on_delete=models.PROTECT,
        related_name="attribute_definitions",
        null=True,
        blank=True,
    )
    service_type = models.ForeignKey(
        ServiceType,
        on_delete=models.PROTECT,
        related_name="attribute_definitions",
        null=True,
        blank=True,
    )
    key = models.CharField(max_length=64)
    label = models.CharField(max_length=128)
    value_type = models.CharField(max_length=16, choices=ValueType.choices)
    allowed_values = models.JSONField(default=list, blank=True)
    is_required = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        scope="game", game__isnull=False, service_type__isnull=True
                    )
                    | models.Q(
                        scope="service_type",
                        game__isnull=True,
                        service_type__isnull=False,
                    )
                ),
                name="catalog_attributedefinition_check_scope_fk_consistency",
            ),
            models.UniqueConstraint(
                fields=["game", "key"],
                condition=models.Q(scope="game"),
                name="catalog_attributedefinition_unique_game_key",
            ),
            models.UniqueConstraint(
                fields=["service_type", "key"],
                condition=models.Q(scope="service_type"),
                name="catalog_attributedefinition_unique_service_type_key",
            ),
        ]
        ordering = ["key"]

    def __str__(self) -> str:
        target = self.game or self.service_type
        return f"{target} · {self.label} ({self.value_type})"
