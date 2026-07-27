# Enforce related-field conventions via system check guardrail

## What to build

Add a `check_fk_related_names` system check to `common/checks.py` (every FK/OneToOne must have an explicit `related_name` — flags any using Django's default `_set` reverse manager). All 12 existing relationships already comply (verified by whole-project audit), so the check passes immediately — its job is purely preventive: the next FK added without `related_name` fails `manage.py check` instead of silently creating a `_set` manager that drifts from the project convention. Extend the `CONTEXT.md` "Model conventions" section with related-field conventions.

## Acceptance criteria

- [ ] `check_fk_related_names` added to `common/checks.py`, registered under `Tags.models`; flags any FK/O2O without explicit `related_name` (error id `common.E010`)
- [ ] Check scoped to project models only (skips Django built-ins like `admin.LogEntry`, `auth.Permission`)
- [ ] `manage.py check` passes (all 12 existing FKs/O2Os comply)
- [ ] `CONTEXT.md` "Model conventions" section extended with related-field conventions (on_delete policy, related_name naming patterns)
- [ ] `pytest -q` green

## Blocked by

- `docs/issues/001-enforce-naming-conventions.md` (shares `common/checks.py` and the `CONTEXT.md` conventions section, both created by issue 001)
