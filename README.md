# Account Renting — Backend

Django + DRF marketplace API for **game account rental** (三角洲行动 first).

| Doc | Purpose |
|-----|---------|
| [`GLOSSARY.md`](GLOSSARY.md) | Domain-Driven Design (DDD) Ubiquitous Language & Bounded Contexts |
| [`CONTEXT.md`](CONTEXT.md) | Domain glossary & model conventions |
| [`docs/prd-phase-a.md`](docs/prd-phase-a.md) | Learning MVP (lifecycle, no real rails) |
| [`docs/prd-phase-b.md`](docs/prd-phase-b.md) | Money rails (Fake gateway, disbursements, provider placeholders) |
| [`.scratch/phase-a/`](.scratch/phase-a/), [`.scratch/phase-b/`](.scratch/phase-b/) | Tickets |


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

Settings: `config.settings.local` (dev), `config.settings.test` (pytest), `config.settings.base` (shared).

## Auth

Username + password + **JWT** (`simplejwt`). No WeChat OAuth yet.

| Method | Path |
|--------|------|
| POST | `/api/v1/auth/register/` |
| POST | `/api/v1/auth/token/` → `{ access, refresh }` |
| POST | `/api/v1/auth/token/refresh/` |
| GET | `/api/v1/me/` |
| GET | `/api/v1/personal/summary/` | 我的 counts + wallet `balance` (not `/dashboard/`) |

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

## Orders (rental lifecycle)

| Method | Path | Notes |
|--------|------|--------|
| POST | `/api/v1/orders/` | `{ "listing_id" }` → `pending` |
| GET | `/api/v1/orders/mine/`, `/orders/<id>/` | Participants |
| POST | `/api/v1/orders/<id>/cancel/` | Buyer, **pending only** |
| POST | `/api/v1/orders/<id>/confirm-login/` | Buyer **and** seller after paid → `active` |

**Complete:** when `ends_at` passed → `completed`, listing free; creates Disbursements.  
Also: `python manage.py complete_expired_orders` or GET order detail (check-on-read).

**Force-cancel:** Admin → Orders → force-cancel (frees listing + `full_refund` disbursement if paid).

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
| POST | `/api/v1/orders/{id}/payments/` | Buyer; amount = rent + deposit |
| GET | `/api/v1/payments/{id}/` | Poll status |
| POST | `/api/v1/payments/fake/webhook/` | Body: `{ "payment_id": N }` or `{ "external_id": "…" }`. If `FAKE_PAYMENT_WEBHOOK_SECRET` is set, send `X-Fake-Payment-Secret`. |

On success: order `paid`, `ends_at`, listing `rented`, sibling pendings cancelled (first-pay-wins).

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
| Order `completed` | `deposit_refund` (buyer), `seller_payout` (seller) — `pending_approval` |
| Admin force-cancel paid/active | `full_refund` (rent+deposit → buyer) — `pending_approval` |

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

## Out of scope (still)

Live WeChat/Alipay SDKs, chat, CS, WebSocket, in-app QR, dynamic listing attributes, commission/handling fee, withdraw-to-bank.
