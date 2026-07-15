"""Catalog: games, service types, and offerings (data, not per-game packages)."""

from django.db import models


class Game(models.Model):
    """A playable title (e.g. 三角洲行动). Rows only — never a code package per game."""

    slug = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class ServiceType(models.Model):
    """Kind of marketplace offering (e.g. account_rental)."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=128)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]

    def __str__(self) -> str:
        return self.name


class Offering(models.Model):
    """Game × ServiceType junction — which services a game exposes."""

    game = models.ForeignKey(Game, on_delete=models.PROTECT, related_name="offerings")
    service_type = models.ForeignKey(
        ServiceType,
        on_delete=models.PROTECT,
        related_name="offerings",
    )
    is_active = models.BooleanField(default=True)
    notes = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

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
