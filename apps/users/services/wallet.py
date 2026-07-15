"""Wallet helpers for UserProfile.balance."""

from decimal import Decimal

from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

from apps.users.models import UserProfile


def get_or_create_profile(*, user: AbstractBaseUser) -> UserProfile:
    profile, _ = UserProfile.objects.get_or_create(user=user)
    return profile


@transaction.atomic
def credit_balance(*, user: AbstractBaseUser, amount: Decimal) -> UserProfile:
    if amount <= 0:
        raise ValueError("Credit amount must be positive.")
    profile, _ = UserProfile.objects.get_or_create(user=user)
    profile = UserProfile.objects.select_for_update().get(pk=profile.pk)
    profile.balance = profile.balance + amount
    profile.save(update_fields=["balance", "updated_at"])
    return profile
