"""Tests for AttributeDefinition model (issue 007)."""

import pytest
from django.db import IntegrityError, transaction

from apps.catalog.models import AttributeDefinition, Game, ServiceType


@pytest.fixture
def game(db):
    return Game.objects.create(slug="delta_force", name="Delta Force")


@pytest.fixture
def service_type(db):
    return ServiceType.objects.create(code="account_rental", name="Account rental")


@pytest.mark.django_db
def test_create_game_scoped_definition(game):
    attr = AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
        allowed_values=["Golden Camo", "Dark Matter"],
    )
    assert attr.game == game
    assert attr.service_type is None
    assert attr.is_required is False
    assert attr.is_active is True
    assert attr.allowed_values == ["Golden Camo", "Dark Matter"]


@pytest.mark.django_db
def test_create_service_type_scoped_definition(service_type):
    attr = AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.SERVICE_TYPE,
        service_type=service_type,
        key="hourly_rate",
        label="Hourly Rate",
        value_type=AttributeDefinition.ValueType.DECIMAL,
    )
    assert attr.service_type == service_type
    assert attr.game is None
    assert attr.allowed_values == []


@pytest.mark.django_db
def test_both_fk_set_raises(game, service_type):
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AttributeDefinition.objects.create(
                scope=AttributeDefinition.Scope.GAME,
                game=game,
                service_type=service_type,
                key="skin",
                label="Skin",
                value_type=AttributeDefinition.ValueType.STRING,
            )


@pytest.mark.django_db
def test_neither_fk_set_raises():
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AttributeDefinition.objects.create(
                scope=AttributeDefinition.Scope.GAME,
                key="skin",
                label="Skin",
                value_type=AttributeDefinition.ValueType.STRING,
            )


@pytest.mark.django_db
def test_duplicate_game_key_raises(game):
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AttributeDefinition.objects.create(
                scope=AttributeDefinition.Scope.GAME,
                game=game,
                key="skin",
                label="Another Skin",
                value_type=AttributeDefinition.ValueType.STRING,
            )


@pytest.mark.django_db
def test_duplicate_service_type_key_raises(service_type):
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.SERVICE_TYPE,
        service_type=service_type,
        key="hourly_rate",
        label="Hourly Rate",
        value_type=AttributeDefinition.ValueType.DECIMAL,
    )
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            AttributeDefinition.objects.create(
                scope=AttributeDefinition.Scope.SERVICE_TYPE,
                service_type=service_type,
                key="hourly_rate",
                label="Another Rate",
                value_type=AttributeDefinition.ValueType.DECIMAL,
            )


@pytest.mark.django_db
def test_same_key_different_games_ok(game):
    other_game = Game.objects.create(slug="valorant", name="Valorant")
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
    )
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.GAME,
        game=other_game,
        key="skin",
        label="Skin",
        value_type=AttributeDefinition.ValueType.STRING,
    )
    assert AttributeDefinition.objects.filter(key="skin").count() == 2


@pytest.mark.django_db
def test_same_key_different_service_types_ok(service_type):
    other_st = ServiceType.objects.create(code="companion", name="Companion")
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.SERVICE_TYPE,
        service_type=service_type,
        key="rate",
        label="Rate",
        value_type=AttributeDefinition.ValueType.DECIMAL,
    )
    AttributeDefinition.objects.create(
        scope=AttributeDefinition.Scope.SERVICE_TYPE,
        service_type=other_st,
        key="rate",
        label="Rate",
        value_type=AttributeDefinition.ValueType.DECIMAL,
    )
    assert AttributeDefinition.objects.filter(key="rate").count() == 2
