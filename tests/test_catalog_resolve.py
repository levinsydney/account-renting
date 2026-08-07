"""Catalog Offering resolve (issue #4 / ADR 0017)."""

import pytest
from django.core.management import call_command

from apps.catalog.errors import CatalogValidationError
from apps.catalog.models import Offering
from apps.catalog.services.resolve_offering import resolve_active_offering


@pytest.fixture
def rental_offering(db) -> Offering:
    call_command("loaddata", "delta_force")
    return Offering.objects.select_related("game", "service_type").get(
        game__slug="delta_force",
        service_type__code="account_rental",
    )


@pytest.mark.django_db
def test_resolve_active_offering_happy(rental_offering) -> None:
    o = resolve_active_offering(
        game_id=rental_offering.game_id, service_type="account_rental"
    )
    assert o.pk == rental_offering.pk


@pytest.mark.django_db
def test_resolve_rejects_inactive(rental_offering) -> None:
    rental_offering.is_active = False
    rental_offering.save(update_fields=["is_active"])
    with pytest.raises(CatalogValidationError):
        resolve_active_offering(
            game_id=rental_offering.game_id, service_type="account_rental"
        )


@pytest.mark.django_db
def test_catalog_does_not_import_listings_for_resolve() -> None:
    import apps.catalog.services.publish_schema as ps
    import apps.catalog.services.resolve_offering as ro
    import apps.catalog.api.views as views

    for mod in (ps, ro, views):
        src = open(mod.__file__).read()
        assert "apps.listings" not in src


def test_listings_create_does_not_reexport_catalog_validation_error() -> None:
    """CatalogValidationError lives in catalog; listings create is not a re-export surface."""
    import apps.listings.services.create as create_mod

    assert "CatalogValidationError" not in getattr(create_mod, "__all__", ())
    assert not hasattr(create_mod, "CatalogValidationError")
