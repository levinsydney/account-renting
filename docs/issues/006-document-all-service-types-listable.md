# Document that all service types are listable

## What to build

Update `CONTEXT.md` to reflect that adding a new ServiceType is now a **pure data
operation** — no code change, no deploy. The "Adding a new ServiceType" playbook
currently describes a "Update the guard" step (step 3, referencing `ACCOUNT_RENTAL_CODE`
in `apps/listings/services/create.py`); that step is removed once issue 005 lands.

The note about Listing fields being rental-shaped (`rent`/`deposit`/`rental_days`) is
**preserved** as a known Phase A limitation — it's still true, just no longer a blocker
for adding service types. Future phases may evolve the field shape per service type;
Phase A accepts the rental-shaped semantics for all service types.

## Acceptance criteria

- [ ] The "Adding a new ServiceType" playbook in `CONTEXT.md` no longer describes a code
      change or guard update — it is a pure data operation:
      Admin → `setup_game` → `verify_catalog`
- [ ] The note about Listing fields being rental-shaped is preserved as a known Phase A
      limitation (not deleted — it's still true)
- [ ] No references to `ACCOUNT_RENTAL_CODE`, "the guard", or "code change" remain in
      `CONTEXT.md`'s "Adding a new ServiceType" section
- [ ] The "Adding a new Game" playbook is unchanged (it was already a pure data operation)

## Blocked by

- Issue 005 (`005-remove-account-rental-guard.md`) — the guard must be removed before
  documenting its absence
