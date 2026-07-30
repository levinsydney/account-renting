"""Listing: seller offer under one Game–service offering."""

from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from common.models import LifecycleModel, TimeStampedModel


class Listing(LifecycleModel):

    class Status(models.TextChoices):
        PENDING_REVIEW = "pending_review", "Pending review"
        ACTIVE = "active", "Active"
        RENTED = "rented", "Rented"
        REJECTED = "rejected", "Rejected"
        ARCHIVED = "archived", "Archived"

    seller = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="listings",
    )
    offering = models.ForeignKey(
        "catalog.Offering",
        on_delete=models.PROTECT,
        related_name="listings",
    )
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    rent = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )
    deposit = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    rental_days = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    # Seller-supplied dynamic fields validated against effective publish schema
    attributes = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=32,
        choices=Status.choices,
        default=Status.PENDING_REVIEW,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.status})"


class ListingReservation(TimeStampedModel):
    """15-minute hold on a listing created when a buyer places an order.

    Released (deleted) when the order is paid. Expired reservations are
    ignored on read — a beat task or check-on-read can sweep them.
    """

    listing = models.ForeignKey(
        Listing,
        on_delete=models.PROTECT,
        related_name="reservations",
    )
    buyer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="listing_reservations",
    )
    expires_at = models.DateTimeField()

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Reservation #{self.pk} (listing={self.listing_id}, buyer={self.buyer_id})"
