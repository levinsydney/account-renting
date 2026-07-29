"""User profile extensions (wallet balance for Phase B seller payouts)."""

from decimal import Decimal

from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class UserProfile(TimeStampedModel):
    """1:1 extension of auth.User — keeps stock User for auth simplicity."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    is_flagged = models.BooleanField(
        default=False,
        help_text="Flagged for safety/fraud (Phase C: audit note only).",
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(balance__gte=0),
                name="users_profile_balance_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"Profile({self.user_id}) balance={self.balance}"
