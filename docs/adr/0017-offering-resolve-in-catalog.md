# 0017. Offering resolve and catalog validation live in catalog

## Status

Accepted

## Context

`resolve_active_offering` and `ListingValidationError` lived under listings create. Catalog `PublishSchemaView` and `publish_schema` validation imported them — reverse app dependency for a pure catalog rule (hall + game → active Offering; attribute schema validate). Architecture candidate 5b; grill 2026-08.

## Decision

- **`resolve_active_offering`** lives in **catalog**. Callers: `create_listing`, publish-schema HTTP, any future matrix consumers.
- Dependency direction: **listings → catalog only** for resolve, schema merge/validate, and catalog domain errors. Catalog must not import listings for these.
- **`CatalogValidationError`** (`DomainError`) for resolve failures and publish-schema attribute validation. **`ListingValidationError`** remains for Listing-only rules (money bounds, game_id vs offering exclusivity, etc.).
- **Minimal seam fix** — no catalog “publish prep” facade that only wraps resolve + validate.
- HTTP status codes stay in adapters: publish-schema maps resolve failure → **404**; create path uses global handler → **400**.
- Deprecated **`offering=`** bridge on create may remain with active-flag checks (optional shared `assert_offering_publishable` in catalog).

## Consequences

- ADR 0012 (seller hall + game, not offering_id) unchanged; this ADR only places the resolve **module**.
- Tests that expected `ListingValidationError` for missing/inactive matrix pairs should expect catalog errors instead.
- Frontend adaptive forms remain out of scope (ADR 0015).
