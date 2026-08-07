# AGENTS.md

Django + DRF modular monolith for a **game account rental** marketplace (三角洲行动 first). Product surface is **API + Django Admin**. `frontend/` is a thin React **test harness only** — never deepen it as product architecture ([ADR 0015](docs/adr/0015-frontend-testing-shell.md)).

## Stack

| Item | Value |
|------|--------|
| Runtime | Python 3.12+ (venv) |
| Deps | **pip** — `requirements.txt` → `requirements/dev.txt` |
| Settings | `config.settings.local` (dev), `config.settings.test` (pytest), `config.settings.beta` |
| API prefix | `/api/v1/` |

## Commands (every backend task)

```bash
source .venv/bin/activate
pytest                          # suite (DJANGO_SETTINGS_MODULE from pytest.ini)
python manage.py check          # model convention gates (common.E001 / E010 / E011)
python manage.py makemigrations --check --dry-run   # when models change
```

Non-standard ops: [`docs/agent/commands.md`](docs/agent/commands.md).

## Rules that apply to every task

1. **Ubiquitous language** — model names, fields, services, serializers, tests, and prose use terms from [`GLOSSARY.md`](GLOSSARY.md). Full definitions and playbooks: [`CONTEXT.md`](CONTEXT.md). Never forbidden aliases (`Customer`, bare `Account` for identity, `Booking`, `state`/`phase`/`stage` for lifecycle, Order status `active` → use `active_rental`).
2. **Backend depth only** — put domain rules in apps under `apps/` and `common/`. Do not add product features or architecture work under `frontend/`.
3. **Live system truth** — current Order FSM, Fake gateway pay path, outbound disbursement, Login QR, and timers are Phase C+ as implemented and accepted ADRs. Treat older Phase A “no QR / no rails” and `backend.md` / `backend-phase1.md` as historical unless you are explicitly auditing history.
4. **Money words** — **Inbound payment** = money-in; **Outbound disbursement** / **Disbursement** = money-out; force-cancel money intent = **Disbursement recipe**. Never call inbound pay “settle”, “Settlement”, or “payment capture.”

## Progressive disclosure (load only when relevant)

| When you are working on… | Read |
|--------------------------|------|
| Domain terms / roles / status names | [`GLOSSARY.md`](GLOSSARY.md) → [`CONTEXT.md`](CONTEXT.md) |
| App seams, services, selectors, signals | [`docs/agent/architecture.md`](docs/agent/architecture.md) |
| Django model naming & FKs | [`docs/agent/django-models.md`](docs/agent/django-models.md) |
| REST, serializers, errors, auth | [`docs/agent/api-conventions.md`](docs/agent/api-conventions.md) |
| Pay, inbound payment, outbound disbursement, force-cancel money | [`docs/agent/money.md`](docs/agent/money.md) |
| Tests & fixtures | [`docs/agent/testing.md`](docs/agent/testing.md) |
| Catalog, halls, publish schema, new games | [`docs/agent/catalog.md`](docs/agent/catalog.md) |
| Why a design exists | [`docs/adr/`](docs/adr/) |
| Product scope for a phase | [`docs/prd-phase-*.md`](docs/) |
| Manager / beta ops | [`docs/MANAGER_PLAYBOOK.md`](docs/MANAGER_PLAYBOOK.md), [`docs/BETA_RUNBOOK.md`](docs/BETA_RUNBOOK.md) |

## Package map (orientation)

| Path | Owns |
|------|------|
| `apps/catalog` | Game, ServiceType (Hall), Offering, publish schema, offering resolve |
| `apps/listings` | Listing lifecycle, ListingReservation, **listing availability** |
| `apps/orders` | Order aggregate, deadline policy, disbursement recipes, login QR, order signals |
| `apps/payments` | Gateways, Payment, checkout, **inbound payment**, **Outbound disbursement**, Disbursement |
| `apps/users` | Auth (JWT shim), profile balance, personal summary |
| `common/` | TimeStampedModel, LifecycleModel, DomainError, checks, exception handler |
| `frontend/` | Test harness — out of agent feature scope |
| `tests/` | Project-level pytest suite |

## Out of scope (do not build unless a PRD/ADR says otherwise)

Live WeChat/Alipay SDKs, SMS/WeChat product login, chat, CS role, WebSocket, withdraw-to-bank, Manager SPA, product frontend, deepening `frontend/`.
