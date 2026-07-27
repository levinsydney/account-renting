"""Set up a new game with its offerings in one operation."""

from dataclasses import dataclass

from django.db import transaction

from apps.catalog.models import Game, Offering, ServiceType


@dataclass
class SetupGameResult:
    """Outcome of setup_game: the game, whether it was newly created, and per-offering results."""

    game: Game
    game_created: bool
    offerings: list[tuple[Offering, bool]]  # (offering, created) pairs


@transaction.atomic
def setup_game(*, slug: str, name: str, service_type_codes: list[str]) -> SetupGameResult:
    """Create a Game (idempotent by slug) + an Offering per service type code.

    Raises ValueError if a service type code doesn't exist in the DB — the
    Manager must create the ServiceType in Admin first.
    """
    game, game_created = Game.objects.get_or_create(
        slug=slug,
        defaults={"name": name, "is_active": True},
    )

    offerings: list[tuple[Offering, bool]] = []
    for code in service_type_codes:
        try:
            service_type = ServiceType.objects.get(code=code)
        except ServiceType.DoesNotExist:
            raise ValueError(
                f"Service type '{code}' not found. Create it in Admin first."
            )
        offering, offering_created = Offering.objects.get_or_create(
            game=game,
            service_type=service_type,
            defaults={"is_active": True},
        )
        offerings.append((offering, offering_created))

    return SetupGameResult(
        game=game,
        game_created=game_created,
        offerings=offerings,
    )
