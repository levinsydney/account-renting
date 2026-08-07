# Architecture (backend)

Load when changing app boundaries, services, signals, timers, or cross-app behavior.

## Shape

**Language-first modular monolith.** Logical bounded contexts ≈ Django apps. Shared DB is fine. Do **not** introduce textbook `domain/` / `application/` / `infrastructure/` folder trees unless pain forces it.

Prefer **deep modules + thin adapters**: cluster rules where they already live (Order model methods, outbound disbursement, deadline policy, listing availability); keep DRF views and Celery tasks as thin callers.

## Layering per app

| Layer | Role | Rules |
|-------|------|--------|
| `models.py` | Aggregate / lifecycle carrier | Transitions and invariants on the model when they are entity-local (especially **Order**). Inherit `LifecycleModel` / `TimeStampedModel`. |
| `services.py` or `services/` | Use cases, multi-step policy | Keyword-only args, `@transaction.atomic` when mutating. Raise `DomainError` subclasses — no HTTP types. |
| `selectors.py` | Read queries | Return querysets/instances; no writes. |
| `signals.py` + receivers | Cross-app seams | Emit domain signals from the owning app; other apps’ receivers are thin adapters into their services. |
| `api/` | HTTP | Parse/auth/status codes; call services/selectors/model methods; serialize. |
| `admin.py` | Manager ops | Same domain methods as API where possible. |
| `tasks.py` / management commands | Schedulers & ops | Thin: query due rows → call domain/policy modules. |

## Ownership (must not re-own)

| Concern | Owner | Consumers must not |
|---------|--------|-------------------|
| Offering resolve (hall + game → Offering) | `apps.catalog` | Re-implement matrix rules inside listings-only modules |
| Listing free / hold / rented | `apps.listings.services.availability` | Mark rented or supersede siblings inside inbound payment |
| Order transitions & force-cancel reason → recipe | `apps.orders` | Interpret blame codes in outbound disbursement |
| Deadline durations & due querysets | `apps.orders.deadline_policy` | Copy timeout numbers into tasks/views |
| Money-in (Payment succeeded → Order paid) | `apps.payments.services.inbound_payment` | Call this “Settlement” / “payment capture” or put it in outbound_disbursement.py |
| Money-out (Disbursements, refunded honesty) | `apps.payments.services.outbound_disbursement` | Queue money-out from random call sites bypassing outbound disbursement |
| Login QR attach | `apps.orders.login_qr` | Signed URL direct-to-storage as the product model |

## Package layouts (current)

### Orders — single facade file

- `apps/orders/services.py` — place, cancel, force-cancel orchestration entry points as used by API/admin.
- Rich transitions live on `Order` (e.g. `mark_as_paid`, `confirm_login`, `complete`, `cancel`).
- `deadline_policy.py`, `disbursement_recipes.py`, `login_qr.py`, `signals.py` stay focused modules beside the facade.

### Payments — **package** (not one mega-file)

```
apps/payments/services/
  __init__.py          # re-exports public API
  checkout.py          # create Payment + gateway client payload only
  inbound_payment.py   # money-in: mark Payment succeeded, Order paid path
  outbound_disbursement.py  # money-out: queue / execute / reject / refunded honesty
```

Public names re-exported from `apps.payments.services`. Prefer imports from the package API over deep private paths when calling from other apps.

### Listings — small services package

- `services/create.py` — create listing (hall + game → catalog resolve).
- `services/lifecycle.py` — approve/reject etc.
- `services/availability.py` — claim hold, expire, assert free for pay, on_paid / release.

## Signals (integration)

Defined on Orders (`apps.orders.signals`): e.g. `order_paid`, `order_completed`, `order_cancelled`, `order_force_cancelled`, `order_refunded`, …

- Listings receivers: occupancy / availability side effects.
- Payments receivers: outbound disbursement queue on complete / force-cancel.

Receivers stay thin: map signal kwargs → one service call. Domain policy stays in the service/model.

## Timers (ADR 0010)

| Kind | Mechanism |
|------|-----------|
| Passive (e.g. complete at `ends_at`) | **Check-on-read** + `complete_expired_orders` |
| Active (ack, login, auto-confirm, asset verification, reservation expiry) | **Celery Beat** thin tasks |

All durations and “who is overdue” live in `deadline_policy`. Tasks only orchestrate.

## Concurrency

- Use `select_for_update()` inside atomic blocks for claim/pay/force-cancel style races.
- Listing reservation: exclusive hold on place; first successful pay wins; siblings cancel as **superseded** (not force-cancel).
