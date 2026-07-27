"""Verify catalog completeness — catch missing offerings and stale chains."""

from dataclasses import dataclass, field

from apps.catalog.models import Game, Offering, ServiceType


@dataclass(frozen=True)
class CatalogGap:
    """A single catalog completeness violation."""

    check: str
    model: str
    identifier: str
    detail: str


@dataclass
class VerifyCatalogResult:
    """Outcome of verify_catalog: list of gaps found (empty = clean)."""

    gaps: list[CatalogGap] = field(default_factory=list)

    @property
    def is_clean(self) -> bool:
        return not self.gaps


def verify_catalog() -> VerifyCatalogResult:
    """Check three invariants:

    1. Every active Game has ≥1 active Offering.
    2. Every active ServiceType has ≥1 active Offering.
    3. No active Offering references an inactive Game or ServiceType (stale chain).
    """
    gaps: list[CatalogGap] = []

    # 1. Active games must have at least one active offering.
    for game in Game.objects.filter(is_active=True):
        if not Offering.objects.filter(game=game, is_active=True).exists():
            gaps.append(CatalogGap(
                check="active_game_has_offering",
                model="Game",
                identifier=game.slug,
                detail=f"Active game '{game.name}' has no active offering.",
            ))

    # 2. Active service types must have at least one active offering.
    for st in ServiceType.objects.filter(is_active=True):
        if not Offering.objects.filter(service_type=st, is_active=True).exists():
            gaps.append(CatalogGap(
                check="active_service_type_has_offering",
                model="ServiceType",
                identifier=st.code,
                detail=f"Active service type '{st.name}' has no active offering.",
            ))

    # 3. Active offerings must not reference inactive parents (stale chain).
    for offering in (
        Offering.objects.filter(is_active=True)
        .select_related("game", "service_type")
    ):
        if not offering.game.is_active:
            gaps.append(CatalogGap(
                check="no_stale_offering_chain",
                model="Offering",
                identifier=str(offering.pk),
                detail=(
                    f"Active offering #{offering.pk} references inactive game "
                    f"'{offering.game.name}'."
                ),
            ))
        if not offering.service_type.is_active:
            gaps.append(CatalogGap(
                check="no_stale_offering_chain",
                model="Offering",
                identifier=str(offering.pk),
                detail=(
                    f"Active offering #{offering.pk} references inactive service type "
                    f"'{offering.service_type.name}'."
                ),
            ))

    return VerifyCatalogResult(gaps=gaps)
