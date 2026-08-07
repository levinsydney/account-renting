# Commands & settings cheat sheet

Load when you need ops commands beyond `pytest` / `check`.

## Everyday

```bash
source .venv/bin/activate
pip install -r requirements.txt

python manage.py migrate
python manage.py loaddata delta_force
python manage.py createsuperuser          # Manager (is_staff)
python manage.py runserver                # API http://127.0.0.1:8000/api/v1/

pytest
python manage.py check
python manage.py makemigrations
python manage.py makemigrations --check --dry-run
```

## Catalog

```bash
python manage.py setup_game --slug "..." --name "..." --service-types account_rental
python manage.py verify_catalog
```

## Orders / timers

```bash
python manage.py complete_expired_orders  # passive completion sweep
# Celery worker + beat required in real/beta for active deadlines (see BETA_RUNBOOK)
```

## Settings modules

| Module | Use |
|--------|-----|
| `config.settings.local` | Dev runserver |
| `config.settings.test` | pytest |
| `config.settings.beta` | Private beta / production-shaped |
| `config.settings.base` | Shared defaults |

Env template: [`.env.example`](../../.env.example). Beta ops: [`docs/BETA_RUNBOOK.md`](../BETA_RUNBOOK.md).

## Frontend harness (smoke only — not agent feature work)

```bash
cd frontend && npm install && npm run dev   # :5173 proxies /api → :8000
```

Do not expand this app as product UI (ADR 0015).
