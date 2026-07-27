"""User registration application service."""

from django.contrib.auth import get_user_model
from django.contrib.auth.models import AbstractBaseUser
from django.db import IntegrityError, transaction

from common.errors import DomainError

User = get_user_model()


class UsernameTakenError(DomainError):
    """Raised when username conflicts at insert time (race-safe)."""


@transaction.atomic
def register_user(*, username: str, password: str) -> AbstractBaseUser:
    """Create a normal User (buyer/seller capabilities come later via usage)."""
    try:
        return User.objects.create_user(username=username, password=password)
    except IntegrityError as exc:
        raise UsernameTakenError(
            "A user with that username already exists.", field="username"
        ) from exc
