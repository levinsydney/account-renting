# Testing

Load when writing or fixing tests.

## How to run

```bash
source .venv/bin/activate
pytest              # quiet by default (pytest.ini addopts = -q)
pytest tests/test_orders.py -q
python manage.py check
```

- Settings: `config.settings.test` via `pytest.ini` (`DJANGO_SETTINGS_MODULE`).
- Celery: eager/sync in test settings — call task functions directly; no broker required.
- DB: mark tests that touch the ORM with `@pytest.mark.django_db`.

## Layout

- Project suite lives under **`tests/`** at repo root (`test_*.py`).
- Prefer extending existing test modules for the same feature area over scattering one-off scripts.

## Patterns in this repo

- **APIClient** + `force_authenticate(user=...)` for authenticated endpoints.
- **URL names** via `reverse("...")` where routes are named.
- **Catalog seed**: `call_command("loaddata", "delta_force")` when an Offering/Game is required.
- Build Listings in the needed status (often create `pending_review` then `approve_listing(...)` from listings lifecycle services).
- Assert both **HTTP status/body** and **ORM state** for lifecycle tests.
- For money paths: prefer **create payment + Fake webhook / inbound payment** over relying on legacy one-shot pay, unless the test’s subject is the legacy gate.

## What good tests bind to

- Ubiquitous status strings and domain errors (not accidental English synonyms).
- Invariants: reservation exclusivity, first-pay-wins supersede, recipe→disbursement types, refunded only after execute.
- Idempotency where the domain promises it (inbound payment, timer tasks).

## Avoid

- Tests that only exist to exercise `frontend/` UI (harness is manual smoke).
- Sleeping for real Celery Beat intervals — invoke policy/task callables with controlled timestamps instead.
- Editing historical migrations to make tests pass.
