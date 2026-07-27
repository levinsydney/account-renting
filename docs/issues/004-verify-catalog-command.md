# `verify_catalog` management command — catalog completeness verification

## What to build

A management command that verifies catalog completeness — catches missing Offerings, inactive chains, and orphaned rows that would silently block sellers from creating Listings. A Manager runs this after setup (or CI runs it after fixture load) to confirm the catalog is wired end-to-end.

Checks three invariants:

1. Every **active Game** has ≥1 **active Offering** (otherwise sellers can't create listings for that game)
2. Every **active ServiceType** has ≥1 **active Offering** (otherwise the service type is unreachable)
3. No **active Offering** references an **inactive Game or ServiceType** (stale chain — the offering appears active but its parent is deactivated)

Reports gaps as a readable table. Exits non-zero when gaps are found (CI-gateable). Follows the existing `complete_expired_orders` pattern: thin `BaseCommand` delegating to a service/selector function.

Documents the "Adding a new ServiceType" playbook in `CONTEXT.md` — a short section covering: create the ServiceType in Admin, run `setup_game` for each game with the new service type, update the `ACCOUNT_RENTAL_CODE` guard in `apps/listings/services/create.py` (a code change — the guard is a deliberate Phase A scope cut, not a data flag), then run `verify_catalog`.

## Acceptance criteria

- [ ] `python manage.py verify_catalog` reports "no gaps" when the catalog is complete (every active game/service_type has active offerings, no stale chains)
- [ ] Reports a gap when an active Game has no active Offering
- [ ] Reports a gap when an active ServiceType has no active Offering
- [ ] Reports a gap when an active Offering references an inactive Game or ServiceType
- [ ] Exits non-zero (return code 1) when gaps are found — CI-gateable
- [ ] Command delegates to a service/selector function, not inline logic in the command
- [ ] Tests cover: complete catalog (no gaps), missing offering for active game, missing offering for active service type, stale chain (active offering → inactive game)
- [ ] `CONTEXT.md` includes an "Adding a new ServiceType" playbook section referencing both `setup_game` and `verify_catalog`, and noting the guard update step

## Blocked by

- `docs/issues/003-setup-game-command.md` (shares the `apps/catalog/management/` directory structure created by issue 003)
