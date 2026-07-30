# Account Renting — Thin client

Minimal Vite + React + TypeScript UI for the Phase A–C API. No WebSockets; order page **polls** every 8s. Manager work stays in Django Admin.

## Setup

```bash
# Backend (repo root)
source .venv/bin/activate
python manage.py runserver

# Frontend
cd frontend
cp .env.example .env   # if needed
npm install
npm run dev
```

Open http://127.0.0.1:5173 — Vite proxies `/api` and `/media` to `http://127.0.0.1:8000`.

`.env` defaults:

| Variable | Purpose |
|----------|---------|
| `VITE_FAKE_PAYMENT_WEBHOOK_SECRET` | Must match Django `FAKE_PAYMENT_WEBHOOK_SECRET` (`dev-fake-webhook-secret` in local) |
| `VITE_ENABLE_FAKE_PAY` | Show **Pay + simulate (Fake)** on pending orders |

## Click-through smoke

1. Register **seller** and **buyer** (two browsers or log out/in).
2. Seller → **Create listing** → submit (`pending_review`).
3. Manager: http://127.0.0.1:8000/admin/ → approve listing → `active`.
4. Buyer → Marketplace → listing → **Rent now**.
5. Order page → **Pay + simulate (Fake)** → status `paid`.
6. Seller (on same order) → **Acknowledge**.
7. Buyer → **Upload login QR** → both parties **Confirm login**.
8. Admin: start rental / wait timers; complete when due; **Disbursements** approve+execute.
9. Seller → **我的** → wallet balance updated.

## Routes

| Path | Notes |
|------|--------|
| `/` | Active listings |
| `/listings/:id` | Detail + rent |
| `/listings/new` | Seller create |
| `/orders/:id` | Lifecycle actions + poll |
| `/me` | Personal summary, listings, orders |
| `/login`, `/register` | JWT auth |

## Out of scope

WebSockets, live WeChat/Alipay UI, chat/CS, Manager SPA, withdraw/KYC.
