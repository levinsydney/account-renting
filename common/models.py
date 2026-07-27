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
