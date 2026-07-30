# 0013. Composable listing publish schemas

- **Status**: Accepted
- **Date**: 2026-07-30

## Context

Different games (and later different halls) need different seller-supplied account parameters. Fixed Listing columns alone are insufficient. Schema must be Manager-configurable data with server-side validation.

## Decision

1. Store field-definition lists as JSON: `ServiceType.listing_schema` (base), `Game.listing_schema` (extras/options), `Offering.listing_schema_override` (pair-level).
2. **Effective schema** merge by field `key` with precedence **Offering override > Game > ServiceType**.
3. Supported field types (minimum): string, text, integer, decimal, boolean, enum (+ options); `required`; optional min/max.
4. Persist seller values on **`Listing.attributes`**. Validate in `create_listing` against effective schema. Unknown keys rejected.
5. Account rental **money fields** (rent, deposit, rental_days) stay typed columns; attributes do not drive pay total.

## Consequences

- Adaptive publish forms can be driven by `GET …/publish-schema/`.
- Schema edits affect new publishes; historical listings keep stored attributes as-is.
- No visual form-builder required; Admin JSON (or simple widgets) is enough for early multi-game.
