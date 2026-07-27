# Enforce model naming conventions via system check + conform violations

## What to build

Create a project-wide system check that enforces the lifecycle-field naming convention: a model's lifecycle `CharField(choices=...)` must be named `status` with inner class `Status`. The check flags `Disbursement.state`/`State` as a violation; conform by renaming to `status`/`Status` across models, admin, services, and tests. Also align two related naming violations surfaced in the audit: `Payment.status` `max_length` 16→32 (all other status fields are 32), and the constraint name `payments_unique_provider_external_id` → `payments_payment_unique_provider_external_id` (all other constraints follow `app_model_descriptor`). Extract a `TimeStampedModel` abstract base (`created_at`/`updated_at`) and retrofit all 8 models to inherit from it — prevents timestamp field drift on new models. Document all model naming conventions in `CONTEXT.md`.

## Acceptance criteria

- [ ] `common/checks.py` exists with `check_lifecycle_field_naming` registered under `Tags.models`; flags any lifecycle choices-field not named `status` (error id `common.E001`)
- [ ] `common` app wired into `INSTALLED_APPS` via `CommonConfig` with `ready()` importing checks
- [ ] `Disbursement.state` renamed to `Disbursement.status`; inner class `State`→`Status`; all references updated across models, admin, services, tests
- [ ] `Payment.status` `max_length` aligned from 16 to 32
- [ ] Constraint `payments_unique_provider_external_id` renamed to `payments_payment_unique_provider_external_id`
- [ ] Migrations generated (RenameField, AlterField, RemoveConstraint+AddConstraint); historical migrations not edited
- [ ] `TimeStampedModel` abstract base created in `common/models.py`; all 8 models inherit from it; explicit `created_at`/`updated_at` removed
- [ ] `makemigrations --check --dry-run` reports no pending migrations from the TimeStampedModel refactor
- [ ] `CONTEXT.md` extended with a "Model conventions" section (lifecycle field, temporal suffix, activation flag, timestamps via TimeStampedModel, constraint name pattern)
- [ ] `manage.py check` passes with zero errors
- [ ] `pytest -q` green

## Blocked by

None - can start immediately.
