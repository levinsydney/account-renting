"""Catalog: games, service types, and offerings (data, not per-game packages)."""

from decimal import Decimal

from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models

from common.models import TimeStampedModel


class Game(TimeStampedModel):
    """A playable title (e.g. 三角洲行动). Rows only — never a code package per game."""

    slug = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    attributes = models.JSONField(default=dict, blank=True)
    # Publish form field defs (list of {key, label, type, required, ...})
    listing_schema = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ServiceType(TimeStampedModel):
    """Kind of marketplace offering (e.g. account_rental). Hall for sellers."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    attributes = models.JSONField(default=dict, blank=True)
    # Base publish form field defs for this hall
    listing_schema = models.JSONField(default=list, blank=True)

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
    # Platform pricing — Admin-configurable per offering, invisible to users
    commission_rate = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0500"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text="Platform commission rate (0.05 = 5%). Deducted from seller payout.",
    )
    handling_fee_rate = models.DecimalField(
        max_digits=5,
        decimal_places=4,
        default=Decimal("0.0500"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("1"))],
        help_text="Handling fee rate charged to buyer (0.05 = 5%). Added to pay total.",
    )
    # Optional field-def overrides for this game×service pair (merged last)
    listing_schema_override = models.JSONField(default=list, blank=True)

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
