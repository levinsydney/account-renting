"""Shared abstract model bases."""

from django.db import models


class TimeStampedModel(models.Model):
    """Self-updating created_at and updated_at fields.

    Inherit from this instead of redefining the timestamps on each model —
    prevents naming drift (e.g., ``created`` vs ``created_at``).
    """

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class LifecycleModel(TimeStampedModel):
    """Abstract base model for domain entities following a lifecycle status machine."""

    status = models.CharField(
        max_length=32,
        db_index=True,
    )

    class Meta:
        abstract = True

