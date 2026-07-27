# AttributeDefinition model + Admin — Manager defines attribute schemas per game/service type

## What to build

A new `AttributeDefinition` model in the catalog app that lets the Manager define
dynamic attribute schemas scoped to **any** Game or **any** ServiceType — existing
or future. The model is generic by construction: the Manager picks which game or
service type a definition applies to via Admin. No game slugs or service type codes
are hardcoded.

The data shape (decision-rich, from the design discussion):

```python
class AttributeDefinition(TimeStampedModel):
    class Scope(models.TextChoices):
        GAME = "game", "Per game"
        SERVICE_TYPE = "service_type", "Per service type"

    class ValueType(models.TextChoices):
        STRING = "string", "String"
        INTEGER = "integer", "Integer"
        DECIMAL = "decimal", "Decimal"
        BOOLEAN = "boolean", "Boolean"

    scope = models.CharField(max_length=16, choices=Scope.choices)
    game = models.ForeignKey(
        Game, on_delete=models.PROTECT, related_name="attribute_definitions",
        null=True, blank=True,
    )
    service_type = models.ForeignKey(
        ServiceType, on_delete=models.PROTECT, related_name="attribute_definitions",
        null=True, blank=True,
    )
    key = models.CharField(max_length=64)        # e.g., "skin"
    label = models.CharField(max_length=128)     # e.g., "Skin" (display)
    value_type = models.CharField(max_length=16, choices=ValueType.choices)
    allowed_values = models.JSONField(default=list, blank=True)  # e.g., ["Golden Camo", "Dark Matter"]; empty = free-text
    is_required = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
```

Constraints (names follow `app_model_descriptor` convention per `CONTEXT.md`):
- `catalog_attributedefinition_unique_game_key` — `UniqueConstraint(fields=["game", "key"], condition=Q(scope="game"))`
- `catalog_attributedefinition_unique_service_type_key` — `UniqueConstraint(fields=["service_type", "key"], condition=Q(scope="service_type"))`
- `catalog_attributedefinition_check_exactly_one_scope` — `CheckConstraint` that exactly one of `game`/`service_type` is set (not both, not neither)

Admin: `AttributeDefinitionAdmin` with `list_display` (label, scope, game, service_type, value_type, is_required, is_active), `list_filter` (scope, value_type, is_active, game, service_type), `autocomplete_fields` ("game", "service_type"), `search_fields` ("key", "label", "game__name", "service_type__code").

No pre-seeding — the Manager creates definitions via Admin after deploy. The model
works for any game/service type, existing or future; adding a new game via
`setup_game` requires zero code changes for attributes.

This issue is model + Admin only — no Listing changes, no API changes, no
`CONTEXT.md` changes (separate issues, blocked by this one).

## Acceptance criteria

- [ ] Manager can create a game-scoped attribute definition (e.g., "skin" for
      delta_force, string type, `allowed_values=["Golden Camo", "Dark Matter"]`)
      via Admin
- [ ] Manager can create a service-type-scoped attribute definition (e.g.,
      "hourly_rate" for a companion service type, decimal type) via Admin
- [ ] Manager can edit and deactivate (`is_active=False`) attribute definitions
      via Admin
- [ ] A game-scoped definition has `game` set and `service_type` null; a
      service-type-scoped definition has `service_type` set and `game` null —
      enforced by a CheckConstraint (creating a definition with both or neither
      raises IntegrityError)
- [ ] `key` is unique per scope target — cannot create two "skin" definitions
      for delta_force (enforced by partial UniqueConstraints)
- [ ] Follows project naming conventions: `TimeStampedModel` base, `is_active`
      flag, explicit `related_name` on both FKs, `on_delete=PROTECT`,
      constraint names follow `app_model_descriptor` pattern
- [ ] `python manage.py makemigrations` generates a clean migration;
      `python manage.py check` passes; `pytest -q` green
- [ ] No changes to `Listing`, the listing API, or `CONTEXT.md` in this issue

## Blocked by

None — can start immediately.
