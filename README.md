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
- Admin: http://127.0.0.1:8000/admin/

### Auth (Phase A Learning MVP)

**Choice:** username + password, **JWT** access/refresh (`djangorestframework-simplejwt`).  
No WeChat/SMS login yet (Phase B+).

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/auth/register/` | `{ "username", "password" }` → user JSON |
| POST | `/api/v1/auth/token/` | `{ "username", "password" }` → `{ "access", "refresh" }` |
| POST | `/api/v1/auth/token/refresh/` | `{ "refresh" }` → new access |
| GET | `/api/v1/me/` | Header `Authorization: Bearer <access>` |
| GET | `/api/v1/personal/summary/` | Auth: 我的 counts + `UserProfile.balance` — **not** under `/dashboard/` |

**Disbursements (Phase B):** Manager queue in Django Admin → actions **Approve and execute** / **Reject**.  
- `deposit_refund` / `full_refund` → Fake gateway refund  
- `seller_payout` → credit `UserProfile.balance`

**Manager (Django Admin):**

```bash
python manage.py createsuperuser
# open /admin/ — staff/superuser = Manager for Phase A
```

Example:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/auth/register/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"secure-pass-123"}'

curl -s -X POST http://127.0.0.1:8000/api/v1/auth/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"alice","password":"secure-pass-123"}'
# use access token:
curl -s http://127.0.0.1:8000/api/v1/me/ \
  -H 'Authorization: Bearer <access>'
```

### Catalog seed

```bash
python manage.py loaddata delta_force
# Seeds Game 三角洲行动 (slug=delta_force), ServiceType account_rental,
# and one active Offering. Manager can edit further in /admin/.
```

| Method | Path |
|--------|------|
| GET | `/api/v1/games/` — active games |
| GET | `/api/v1/service-types/` — active service types |
| GET | `/api/v1/offerings/` — active offerings (game + service nested) |

### Listings

| Method | Path | Notes |
|--------|------|--------|
| GET | `/api/v1/listings/` | Public: **active** only |
| POST | `/api/v1/listings/` | Auth: create → `pending_review` |
| GET | `/api/v1/listings/mine/` | Auth: seller's listings |
| GET | `/api/v1/listings/<id>/` | Public: **active** detail only |

Manager **approve/reject** in Django Admin (actions on Listings).

### Orders

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/orders/` | Auth: `{ "listing_id" }` → `pending`; snapshots rent/deposit/days |
| GET | `/api/v1/orders/mine/?role=buyer\|seller` | Auth: own orders (`role` optional) |
| GET | `/api/v1/orders/<id>/` | Auth: buyer or seller only |
| POST | `/api/v1/orders/<id>/cancel/` | Auth: **buyer** only, while `pending` |
| POST | `/api/v1/orders/<id>/pay/` | Auth: **buyer** sim-pay → `paid`; listing `rented`; sibling pendings cancelled; `ends_at = paid_at + rental_days` (24h×days) |
| POST | `/api/v1/orders/<id>/confirm-login/` | Auth: **buyer or seller**; after `paid`; both must confirm → `active` (no auto-confirm) |

Cannot order your own listing; listing must be `active`. Multiple pendings per listing OK until first pay wins. **No real payment gateway** — pay is simulated.

**Rental end (Phase A):** when `ends_at` has passed, order → `completed` and listing → `active` again.  
Triggered on **order detail GET** (check-on-read) and/or:

```bash
python manage.py complete_expired_orders
```

**Manager force-cancel:** Django Admin → Orders → action “Force-cancel selected (paid/active) and free listing”.

## Tests

```bash
source .venv/bin/activate
pytest
```

## Project layout

| Package | Role |
|---------|------|
| `config/` | Settings, root URLs, WSGI/ASGI |
| `apps/users` | Register, JWT login, `/me/`, personal summary |
| `apps/catalog` | Games, service types, offerings |
| `apps/listings` | Listings |
| `apps/orders` | Orders / rental flow |
| `apps/payments` | Payment gateways (Fake default; WeChat/Alipay later) |
| `apps/dashboard` | Manager system monitor (later) |
| `common/` | Shared HTTP helpers |

### Payments (Phase B)

- Setting: `PAYMENT_GATEWAY=fake` (default). Also accepts `wechat` / `alipay` (placeholders).
- Gateway port: `apps.payments.gateways` — `get_payment_gateway()`, Fake / WeChat / Alipay adapters.

**Production later (env / settings):**

| Provider | Settings |
|----------|----------|
| WeChat | `WECHAT_PAY_APP_ID`, `WECHAT_PAY_MCH_ID`, `WECHAT_PAY_API_KEY`, cert paths, `WECHAT_PAY_NOTIFY_URL` → `/api/v1/payments/wechat/notify/` |
| Alipay | `ALIPAY_APP_ID`, `ALIPAY_APP_PRIVATE_KEY`, `ALIPAY_PUBLIC_KEY`, `ALIPAY_NOTIFY_URL` → `/api/v1/payments/alipay/notify/` |

Until those are set, WeChat/Alipay raise **not configured**; notify endpoints return **503**. Keep `PAYMENT_GATEWAY=fake` for local/private beta.

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/orders/{id}/payments/` | Buyer; create Fake checkout (`created`) |
| GET | `/api/v1/payments/{id}/` | Buyer/seller; poll status |
| POST | `/api/v1/payments/fake/webhook/` | Mark payment succeeded → order `paid` (same first-pay-wins as before). If `FAKE_PAYMENT_WEBHOOK_SECRET` is set, send header `X-Fake-Payment-Secret`. |
| POST | `/api/v1/orders/{id}/pay/` | **Compat:** create payment + succeed in one step (still uses Fake gateway) |

Example Fake checkout:

```bash
# after login token + pending order id
curl -s -X POST http://127.0.0.1:8000/api/v1/orders/1/payments/ \
  -H "Authorization: Bearer $ACCESS"
curl -s -X POST http://127.0.0.1:8000/api/v1/payments/fake/webhook/ \
  -H "Content-Type: application/json" \
  -d '{"payment_id": 1}'
```

Settings modules: `config.settings.local` (dev), `config.settings.test` (pytest).

## Phase A scope

See PRD. Out of scope for now: real WeChat/Alipay, chat, WebSocket, dynamic listing schemas.
