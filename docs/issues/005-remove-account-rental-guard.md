# Remove the `account_rental` listing guard — all service types flow through the full chain

## What to build

The listing-create service currently rejects any Offering whose `service_type.code`
is not `"account_rental"` (the `ACCOUNT_RENTAL_CODE` guard). This is the **only** place
in the codebase that branches on a specific service type — the entire downstream chain
(Listing → Order → Payment → Disbursement) is service-type-agnostic by design. Removing
the guard completes the "Django batteries convention": any active Game × ServiceType ×
Offering flows through the full rental lifecycle with no code change, no deploy.

The `is_active` flags on Game, ServiceType, and Offering already provide the staging
gate — a Manager creates a new service type inactive, sets up offerings, runs
`verify_catalog`, flips `is_active=True` when ready. No separate `allow_listings` flag
is needed; `is_active` is the gate.

The Listing model's fields (`rent`, `deposit`, `rental_days`) are rental-shaped — this
is a known Phase A limitation, **not** a blocker. Non-rental service types (companion,
trading) will use these fields with rental semantics until a future phase introduces
per-service-type field schemas. This issue does **not** change the field shape.

This issue is code-only — no `CONTEXT.md` changes (separate issue, blocked by this one).

## Acceptance criteria

- [ ] A Listing can be created against any active Offering, regardless of
      `service_type.code` (e.g., a "companion" service type succeeds)
- [ ] The existing `is_active` checks on Offering/Game/ServiceType remain as the
      staging gate — no new gating mechanism is introduced
- [ ] The `ACCOUNT_RENTAL_CODE` constant and its import are removed (no dead code left
      behind in `apps/listings/constants.py` or its callers)
- [ ] The test that pinned the old guard behavior (`test_create_rejects_non_rental_service`)
      is replaced by a test asserting non-`account_rental` service types are now accepted
- [ ] No production code branches on `service_type.code` — the `is_active` check is the
      only gate (verified by grep: `service_type.code` should not appear in any service
      or view outside of tests)
- [ ] `python manage.py check` passes; `pytest -q` green;
      `python manage.py makemigrations --check --dry-run` reports no changes
- [ ] No changes to `CONTEXT.md` in this issue

## Blocked by

None — can start immediately.
