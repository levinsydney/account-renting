# Listing `attributes` JSONField + API validation against definitions

## What to build

Add an `attributes` JSONField to the `Listing` model (default `dict`, blank) so
sellers can supply attribute values when publishing a listing. The listing-create
service validates the `attributes` dict against `AttributeDefinition` rows scoped
to the listing's game **and** service type — the listing inherits definitions from
both scopes (the union).

Validation rules (strict):
- **Required**: attributes with `is_required=True` on any matching definition must
  be present in the dict
- **Type**: each value must match its definition's `value_type` (string → `str`,
  integer → `int`, decimal → `str` or `Decimal`, boolean → `bool`)
- **Allowed values**: if a definition's `allowed_values` list is non-empty, the
  value must be in that list; if empty, any value of the correct type is accepted
- **Unknown keys rejected**: keys not present in any definition for the listing's
  game or service type are rejected (prevents typos, forces Manager to define
  attributes before sellers can use them)

The listing read API (`ListingSerializer`) returns the `attributes` dict.

This issue builds on the `AttributeDefinition` model from issue 007. Existing
listings (created before this change) get `attributes={}` via the migration
default — no backfill needed.

## Acceptance criteria

- [ ] A Listing can be created with `{"skin": "Golden Camo"}` when delta_force
      has a game-scoped "skin" definition (string, `allowed_values` includes
      "Golden Camo")
- [ ] A Listing is rejected (400) when `attributes` contains a key not defined
      for the listing's game or service type
- [ ] A Listing is rejected when a required attribute (`is_required=True`) is
      missing
- [ ] A Listing is rejected when a value doesn't match the definition's
      `value_type` (e.g., string value for an integer attribute)
- [ ] A Listing is rejected when a value is not in the definition's
      `allowed_values` list (when the list is non-empty)
- [ ] A Listing can be created with empty `attributes` (`{}`) when no required
      attributes are defined for the listing's game/service type
- [ ] A Listing can be created with no `attributes` field in the payload at all
      (defaults to `{}`)
- [ ] Listing read API returns the `attributes` dict in the response
- [ ] Existing listings have `attributes={}` after the migration (default)
- [ ] `python manage.py makemigrations` generates a clean migration;
      `python manage.py check` passes; `pytest -q` green (existing tests still
      pass — `attributes` is optional with a default)

## Blocked by

- Issue 007 (`007-attribute-definition-model.md`) — validation depends on the
  `AttributeDefinition` model existing
