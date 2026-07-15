"""User registration application service."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractBaseUser
from django.db import transaction

User = get_user_model()


@transaction.atomic
def register_user(*, username: str, password: str) -> AbstractBaseUser:
    """Create a normal User (buyer/seller capabilities come later via usage)."""
    return User.objects.create_user(username=username, password=password)
