# Update CONTEXT.md — document the attribute schema feature

## What to build

`CONTEXT.md` currently explicitly defers dynamic attribute schemas to a later
phase. After issues 007 and 008 land, this is no longer accurate — the platform
now supports Admin-configurable attribute definitions per game and per service
type, with JSONField storage on Listing and strict API validation.

This issue updates `CONTEXT.md` to reflect the new reality:

1. **Remove the deferral language**:
   - Line 54: "No dynamic per-game attribute schema in Phase A." → remove
   - Line 58: "No dynamic `attributes` schema engine in Phase A." → remove
   - Line 59: "Listing attributes / jsonschema-driven forms (later phase)" → remove

2. **Add a new "Attribute schema" section** (under Model conventions or as its
   own top-level section) documenting:
   - `AttributeDefinition` model: per-game and per-service-type scope, value types
     (string/integer/decimal/boolean), optional `allowed_values` list, `is_required`
   - Listing stores values in an `attributes` JSONField (default `{}`)
   - Validation is strict: unknown keys rejected, required attributes enforced,
     type-checked, allowed-values-checked
   - Manager configures definitions via Django Admin — no code change needed for
     new games or service types

3. **Update the "Listing fields" section** to include the `attributes` JSONField
   alongside the existing fixed fields (title, description, rent, deposit,
   rental_days)

4. **Close the per-service-type gap**: the original `CONTEXT.md` explicitly
   deferred per-game attribute schemas but never mentioned per-service-type
   attribute schemas. The new section documents both scopes symmetrically.

## Acceptance criteria

- [ ] No references to "No dynamic per-game attribute schema" or "No dynamic
      `attributes` schema engine" remain in `CONTEXT.md`
- [ ] The "Listing attributes / jsonschema-driven forms (later phase)" avoid
      line is removed
- [ ] A new "Attribute schema" section documents: `AttributeDefinition` model,
      per-game and per-service-type scope, `allowed_values`, `is_required`,
      JSONField storage on Listing, strict validation, Admin-configurable
- [ ] The "Listing fields" section includes `attributes` as a field
- [ ] Per-game and per-service-type attribute schemas are documented
      symmetrically (no gap)
- [ ] No code changes in this issue — `CONTEXT.md` only

## Blocked by

- Issue 007 (`007-attribute-definition-model.md`) — the model must exist before
  documenting it
- Issue 008 (`008-listing-attributes-jsonfield.md`) — the Listing field and
  validation must exist before documenting how they work
