# Backend private-beta runbook (API + Admin)

API-only beta. Thin React under `frontend/` is a **test harness**, not product UI.

## Auth posture

| Mechanism | Role |
|-----------|------|
| Username/password register + JWT | **Dev/test identity shim** (closed on beta settings) |
| SMS login | Product target — **not built** |
| WeChat scan/OAuth | Product target — **not built** |

Seed Users: `createsuperuser` or Admin when open register is off.

## Boot (beta settings)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export DJANGO_SETTINGS_MODULE=config.settings.beta
export SECRET_KEY='long-random-string'
export ALLOWED_HOSTS='localhost,127.0.0.1'
export PAYMENT_GATEWAY=fake
export FAKE_PAYMENT_WEBHOOK_SECRET='long-random-webhook-secret'
export CELERY_BROKER_URL=redis://localhost:6379/0
export CELERY_RESULT_BACKEND=redis://localhost:6379/0

python manage.py migrate
python manage.py loaddata delta_force   # or setup_game
python manage.py createsuperuser
python manage.py collectstatic --noinput   # if serving static for Admin
python manage.py runserver                # or gunicorn config.wsgi
```

Env template: [`.env.example`](../.env.example).

### Required env (beta)

| Variable | Notes |
|----------|--------|
| `SECRET_KEY` | Required; must not be the insecure Learning-MVP default |
| `ALLOWED_HOSTS` | Comma-separated |
| `PAYMENT_GATEWAY` | Default `fake` |
| `FAKE_PAYMENT_WEBHOOK_SECRET` | Required when gateway is `fake` |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | Redis for timers |

## Timers (Celery Beat)

Order deadline policy is enforced by scheduled tasks (seller ack, login, auto-confirm, asset verification, expired reservations) plus check-on-read on order detail.

```bash
# Redis must be up
celery -A config worker -l info
celery -A config beat -l info
```

Schedules live in base settings (`CELERY_BEAT_SCHEDULE`).

### Without Beat (not recommended)

- Check-on-read still runs `complete()` on order GET.
- Management command: `python manage.py complete_expired_orders`
- Other deadlines may lag until tasks run — accept delayed side effects knowingly.

## Money (Fake)

```text
POST /api/v1/orders/{id}/payments/          # create Payment
POST /api/v1/payments/fake/webhook/         # only if PAYMENT_GATEWAY=fake
  Header: X-Fake-Payment-Secret: <secret>   # required when secret is set
```

If `PAYMENT_GATEWAY` is not `fake`, Fake webhook returns **403** and does not mark paid.

Money-out: Manager executes **Disbursements** in Admin (see [MANAGER_PLAYBOOK.md](MANAGER_PLAYBOOK.md)).

Live WeChat/Alipay: later phase (placeholders only).

## Smoke without open register

1. Create seller + buyer in Admin (or shell `create_user`).
2. Obtain JWT: `POST /api/v1/auth/token/` with username/password.
3. Seller creates Listing → Manager approves → Buyer order → payment → Fake webhook (with secret) → ack → QR → confirm → complete → execute Disbursements.

Optional harness: `frontend/` or `scripts/smoke_test.sh` (script assumes open register — for local/test settings).

## Health

`GET /api/v1/health/` — use for load balancer probes.

## OpenAPI / schema docs

Beta settings inherit the same OpenAPI routes as base (no lockdown in Phase E):

| Path | Purpose |
|------|---------|
| `/api/docs/` | Swagger UI (drf-spectacular) |
| `/api/redoc/` | ReDoc |
| `/api/schema/` | OpenAPI schema |

Protect at the edge (VPN / private network) if you do not want schema public on a hosted beta.
