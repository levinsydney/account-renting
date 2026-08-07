# Django model conventions

Load when adding/changing models, FKs, constraints, or status fields. Enforced by `common/checks.py` — `python manage.py check` fails on violation. Documented source: [`CONTEXT.md`](../../CONTEXT.md) (Model conventions).

## Bases

| Base | Use |
|------|-----|
| `common.models.TimeStampedModel` | All domain models that need `created_at` / `updated_at`. **Never** redefine those fields. |
| `common.models.LifecycleModel` | Entities with a lifecycle `status` field (extends TimeStampedModel). |

## Naming

| Concern | Rule |
|---------|------|
| Lifecycle field | Must be named **`status`** with inner class **`Status`** (`TextChoices`). Never `state`, `phase`, or `stage`. → `common.E001` |
| Temporal fields | `_at` suffix: `paid_at`, `ends_at`, `succeeded_at`, `approved_at`, `executed_at` |
| Activation flag | `is_active` |
| Constraint names | `app_model_descriptor` (e.g. `payments_payment_unique_provider_external_id`, `catalog_offering_unique_game_service`) |
| Domain aliases | No forbidden field names (`customer`, `ad`, `booking`, `trade`, …) → `common.E011` |

## Related fields

- **`on_delete=PROTECT`** by default. Use `CASCADE` only for true ownership (child meaningless without parent, e.g. profile → user).
- **Always set `related_name`** — never rely on Django’s default `_set`. → `common.E010`
- **`related_name` patterns:**
  - 1:1 → singular (`profile`)
  - 1:N → plural (`listings`, `orders`, `payments`)
  - Role disambiguation → `_as_role` (`orders_as_buyer`, `orders_as_seller`)
- Do not use `related_name="+"` or `db_constraint=False` without a documented reason (ADR/issue note).

## Status vs other concepts

- Listing `status` and Order `status` are different enums. **Listing `active` ≠ Order `active_rental`.** Always qualify in code comments and docs.
- Order terminal **refunded** means buyer-bound disbursements were **executed**, not merely queued.

## Migrations

- Generate migrations for renames/alters; **do not edit historical migrations**.
- After model changes: `makemigrations` then `makemigrations --check --dry-run` clean, and `manage.py check` clean.
