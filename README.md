# Account Renting — Phase A (Learning MVP)

Game-account **rental** backend (Django + DRF). Phase A uses **simulated payment** and a thin order flow.

- Product: [`docs/prd-phase-a.md`](docs/prd-phase-a.md)
- Glossary: [`CONTEXT.md`](CONTEXT.md)
- Tickets: [`.scratch/phase-a/`](.scratch/phase-a/)

## Requirements

- Python 3.12+ (developed on 3.14 with Django 6)
- Virtualenv recommended

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

- API base: http://127.0.0.1:8000/api/v1/
- Health: http://127.0.0.1:8000/api/v1/health/
- Admin: http://127.0.0.1:8000/admin/ (create a superuser when you need it)

## Tests

```bash
source .venv/bin/activate
pytest
```

## Project layout

| Package | Role |
|---------|------|
| `config/` | Settings, root URLs, WSGI/ASGI |
| `apps/users` | Auth / user (later tickets) |
| `apps/catalog` | Games, service types, offerings |
| `apps/listings` | Listings |
| `apps/orders` | Orders / rental flow |
| `apps/dashboard` | Manager system monitor (later) |
| `common/` | Shared HTTP helpers |

Settings modules: `config.settings.local` (dev), `config.settings.test` (pytest).

## Phase A scope

See PRD. Out of scope for now: real WeChat/Alipay, chat, WebSocket, dynamic listing schemas.
