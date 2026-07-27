# `setup_game` management command — one-command Game + Offering creation

## What to build

A management command that creates a Game row plus Offering rows for specified service types in one shot — so a Manager can add a new game to the platform without navigating multiple Admin screens. Idempotent (`get_or_create` by slug on Game, by game+service_type on Offering). Follows the existing `complete_expired_orders` command pattern: a thin `BaseCommand` that delegates to a service function.

Usage:

```
python manage.py setup_game --slug "new_game" --name "New Game" --service-types account_rental
```

Creates the `apps/catalog/management/` directory structure (the first management command in the catalog app). If a service type code doesn't exist in the DB, reports a clear error and creates nothing. Reports what was created vs. already existed.

Does NOT create ServiceType rows — those are platform-level, not per-game. Does NOT touch the `create_listing` guard or any existing code outside the new command/service.

Documents the "Adding a new Game" playbook in `CONTEXT.md` — a short section showing the command invocation and the follow-up `verify_catalog` step.

## Acceptance criteria

- [ ] `apps/catalog/management/` directory structure exists (`__init__.py`, `commands/__init__.py`)
- [ ] `python manage.py setup_game --slug "new_game" --name "New Game" --service-types account_rental` creates a Game (is_active=True) + an Offering (is_active=True), reports success
- [ ] Running the same command again is idempotent — reports "already exists", creates no duplicate rows
- [ ] `--service-types` accepts multiple values (e.g., `--service-types account_rental companion`)
- [ ] Unknown service type code → clear error message (e.g., `Service type 'companion' not found. Create it in Admin first.`), creates nothing
- [ ] Command delegates to a service function in `apps/catalog/services/` — not inline logic in the command
- [ ] Tests cover: create new game + offering, idempotency on re-run, unknown service type error, multiple service types
- [ ] `CONTEXT.md` includes an "Adding a new Game" playbook section referencing the command

## Blocked by

None - can start immediately.
