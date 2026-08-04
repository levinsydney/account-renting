# Account Renting

Django + DRF marketplace API for **game account rental** (三角洲行动 first), plus a **thin React client**.

| Doc | Purpose |
|-----|---------|
| [`GLOSSARY.md`](GLOSSARY.md) | Domain-Driven Design (DDD) Ubiquitous Language & Bounded Contexts |
| [`CONTEXT.md`](CONTEXT.md) | Domain glossary & model conventions |
| [`docs/prd-phase-a.md`](docs/prd-phase-a.md) | Learning MVP (lifecycle, no real rails) |
| [`docs/prd-phase-b.md`](docs/prd-phase-b.md) | Money rails (Fake gateway, disbursements, provider placeholders) |
| [`docs/prd-phase-c.md`](docs/prd-phase-c.md) | Core rental lifecycle (FSM, pricing, timers, safety rails) |
| [`docs/prd-phase-d-catalog-publish.md`](docs/prd-phase-d-catalog-publish.md) | Catalog matrix & publish schemas |
| [`docs/prd-phase-e-backend-beta.md`](docs/prd-phase-e-backend-beta.md) | Backend private-beta / production rails |
| [`docs/MANAGER_PLAYBOOK.md`](docs/MANAGER_PLAYBOOK.md) | Manager Admin ops checklist |
| [`docs/BETA_RUNBOOK.md`](docs/BETA_RUNBOOK.md) | API-only beta deploy (settings, Celery, Fake pay) |
| [`.env.example`](.env.example) | Env vars for beta boot |
| [`.scratch/phase-e/`](.scratch/phase-e/) | Phase E tickets |


## Requirements

- Python 3.12+ (developed on 3.14 with Django 6)
- Virtualenv recommended

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py loaddata delta_force
python manage.py createsuperuser   # Manager (staff)
python manage.py runserver
```

- API: http://127.0.0.1:8000/api/v1/
- Health: http://127.0.0.1:8000/api/v1/health/
- Admin: http://127.0.0.1:8000/admin/

Settings: `config.settings.local` (dev), `config.settings.test` (pytest), `config.settings.beta` (private beta), `config.settings.base` (shared).

**Product surface:** **API + Django Admin**. See [docs/BETA_RUNBOOK.md](docs/BETA_RUNBOOK.md).

### Thin client (test harness only)

```bash
cd frontend
npm install
npm run dev   # http://127.0.0.1:5173 — proxies /api → :8000
```

The React app under `frontend/` is a **test harness** for smoke clicks — not private-beta product UI. Manager work stays in Admin ([docs/MANAGER_PLAYBOOK.md](docs/MANAGER_PLAYBOOK.md)).

## Auth

| Mechanism | Status |
|-----------|--------|
| Username + password + **JWT** | **Dev/test identity shim** (`simplejwt`). Open self-register controllable via `ALLOW_OPEN_REGISTRATION` (on in local/test; **off** in `config.settings.beta`). |
| SMS login | Product target — **not built** |
| WeChat scan / OAuth | Product target — **not built** |

When open register is off, seed Users via Admin or `createsuperuser`, then `POST /auth/token/`.

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/auth/register/` | Dev/test shim; **403** if open register off |
| POST | `/api/v1/auth/token/` | JWT `{ access, refresh }` |
| POST | `/api/v1/auth/token/refresh/` | |
| GET | `/api/v1/me/` | |
| GET | `/api/v1/personal/summary/` | 我的 counts + wallet `balance` |

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"secure-pass-123"}'
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"secure-pass-123"}'
```

## Catalog & listings

```bash
python manage.py loaddata delta_force   # 三角洲行动 × account_rental
```

| Method | Path | Notes |
|--------|------|--------|
| GET | `/api/v1/games/`, `service-types/`, `offerings/` | Active catalog |
| POST | `/api/v1/listings/` | Seller → `pending_review` |
| GET | `/api/v1/listings/`, `/listings/<id>/` | Public **active** only |
| GET | `/api/v1/listings/mine/` | Seller’s listings |

**Manager:** Admin → approve/reject listings.

## Orders (rental lifecycle — Phase C)

Happy path: `pending → paid → login_pushed → asset_verification → active_rental → completed → refunded`.

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/orders/` | `{ "listing_id" }` → `pending` + 15-min exclusive reservation |
| GET | `/api/v1/orders/mine/`, `/orders/<id>/` | Participants; includes `login_qr_url`, `force_cancel_reason`, `refunded_at` |
| POST | `/api/v1/orders/<id>/cancel/` | Buyer, **pending only** (releases reservation) |
| POST | `/api/v1/orders/<id>/acknowledge/` | Seller, `paid → login_pushed` |
| POST | `/api/v1/orders/<id>/login-qr/` | Buyer multipart QR upload (`login_pushed` only) |
| POST | `/api/v1/orders/<id>/confirm-login/` | Buyer **and** seller on `login_pushed` → dual confirm → `asset_verification` |
| POST | `/api/v1/orders/<id>/report-asset-mismatch/` | Buyer during verification → cancel + full refund |

**Pay total** = rent + handling fee + deposit. Commission/handling **rates** are not exposed in API.

**Timers (Celery Beat + Redis):** seller-ack 30m, login 1h, auto-confirm 15m, asset-verification 10m, expired reservations 1m.

**Complete:** when `ends_at` passed → `completed`; creates Disbursements (`deposit_refund`, `seller_payout` net commission).  
Also: `python manage.py complete_expired_orders` or GET order detail (check-on-read).

**Force-cancel:** Admin → Orders → force-cancel **with reason** (money path by reason).  
**Start rental:** Admin → Orders → start rental (`asset_verification → active_rental`).

---

## Phase B — payments & disbursements

### Preferred pay flow (Fake gateway)

Default `PAYMENT_GATEWAY=fake`. **Do not use live WeChat/Alipay until configured.**

```text
pending order
  → POST /api/v1/orders/{id}/payments/     # Payment created
  → POST /api/v1/payments/fake/webhook/    # Payment succeeded → order paid
```

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/orders/{id}/payments/` | Buyer; amount = rent + handling fee + deposit |
| GET | `/api/v1/payments/{id}/` | Poll status |
| POST | `/api/v1/payments/fake/webhook/` | Body: `{ "payment_id": N }` or `{ "external_id": "…" }`. If `FAKE_PAYMENT_WEBHOOK_SECRET` is set, send `X-Fake-Payment-Secret`. |

On success: order `paid`, `ends_at`, listing `rented`, reservation released; race-sibling pendings cancelled.

### Deprecated: one-shot pay

`POST /api/v1/orders/{id}/pay/` creates a Fake payment and succeeds immediately.

| Setting | Default | Meaning |
|---------|---------|---------|
| `ALLOW_LEGACY_ONE_SHOT_PAY` | **`False`** (base) | Endpoint returns **404** |
| local/test | `True` | Still available for convenience / suite |

**Clients should migrate** to payments + webhook. Logs a deprecation warning when used.

### Disbursements (Manager money-out)

After **paid**, money-out needs Manager approval (not auto).

| When | Disbursements created |
|------|------------------------|
| Order `completed` | `deposit_refund` (buyer), `seller_payout` (rent net commission → seller) — `pending_approval` |
| Force-cancel `seller_fault` / `mutual_agree` / `platform_error` / `safety_fraud` | `full_refund` (rent + fee + deposit → buyer) |
| Force-cancel `buyer_fault` | `cancellation_payout_to_seller` (rent net commission + deposit → seller wallet) |

After all buyer-bound disbursements are executed, order → `refunded`.
**Admin → Disbursements:**

- **Approve and execute** — refunds via gateway (Fake); `seller_payout` credits `UserProfile.balance`
- **Reject** — mark rejected with reason

### WeChat / Alipay (placeholders)

| Setting | |
|---------|--|
| `PAYMENT_GATEWAY` | `fake` (default), or `wechat` / `alipay` when live |
| WeChat | `WECHAT_PAY_APP_ID`, `WECHAT_PAY_MCH_ID`, `WECHAT_PAY_API_KEY`, cert paths, `WECHAT_PAY_NOTIFY_URL` |
| Alipay | `ALIPAY_APP_ID`, `ALIPAY_APP_PRIVATE_KEY`, `ALIPAY_PUBLIC_KEY`, `ALIPAY_NOTIFY_URL` |

Notify stubs: `POST /api/v1/payments/wechat/notify/`, `…/alipay/notify/` → **503** if not configured.

---

## Smoke path (private beta / Fake)

```bash
# 1. migrate + seed + superuser (above)
# 2. Register seller + buyer, get JWT for each
# 3. Seller creates listing; Manager approves in Admin
# 4. Buyer:
curl -s -X POST http://127.0.0.1:8000/api/v1/orders/ \
  -H "Authorization: Bearer $BUYER_TOKEN" -H 'Content-Type: application/json' \
  -d '{"listing_id": 1}'
curl -s -X POST http://127.0.0.1:8000/api/v1/orders/1/payments/ \
  -H "Authorization: Bearer $BUYER_TOKEN"
curl -s -X POST http://127.0.0.1:8000/api/v1/payments/fake/webhook/ \
  -H 'Content-Type: application/json' -d '{"payment_id": 1}'
# 5. Buyer + seller confirm-login
# 6. Wait until ends_at or: python manage.py complete_expired_orders
# 7. Admin → Disbursements → approve and execute
# 8. GET /api/v1/personal/summary/ as seller → balance increased
```

## Tests

```bash
source .venv/bin/activate
pytest
```

## Project layout

| Package | Role |
|---------|------|
| `config/` | Settings, URLs, WSGI/ASGI |
| `apps/users` | Auth, profile balance, personal summary |
| `apps/catalog` | Games, service types, offerings |
| `apps/listings` | Listings |
| `apps/orders` | Rental order FSM |
| `apps/payments` | Gateways, Payment, Disbursement |
| `apps/dashboard` | Reserved (Manager monitor; Admin used for now) |
| `common/` | Shared helpers |
| `frontend/` | Test harness only (not product UI) |

## Out of scope (still)

Live WeChat/Alipay SDKs, SMS/WeChat product login, chat, CS, WebSocket, withdraw-to-bank, Manager SPA, product frontend.
