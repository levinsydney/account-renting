# 0010. Hybrid timer strategy: check-on-read + Celery

## Status

Accepted

## Context

The Order lifecycle has two categories of time-based transitions:

1. **Passive transitions** — only need to happen when someone reads the order. Example: `complete()` when `ends_at` has passed. If nobody looks at the order, completing it late is harmless.

2. **Active transitions** — must fire proactively even when nobody is reading the order. Examples: seller ack deadline (30 min), login deadline (1h), auto-confirm (15 min), asset verification expiry (10 min). If these don't fire, the buyer is stuck waiting or the rental starts late.

Running everything through Celery would add unnecessary overhead for passive transitions. Running everything check-on-read would leave active deadlines unenforced when nobody accesses the order.

## Decision

Use a **hybrid** strategy:

- **Check-on-read** for passive transitions: `complete()` is called on `GET /orders/{id}/` and via the `complete_expired_orders` management command. No Celery task needed.
- **Celery Beat** for active transitions: 4 timer tasks fire on a schedule (every 2–5 minutes) and proactively enforce deadlines.

The Celery tasks are **thin orchestration** — they query for due orders and call model methods. All business logic stays in the model layer, making the tasks trivial to test (call directly as functions, no Celery worker needed).

## Consequences

- Celery + Redis are now infrastructure dependencies for production.
- In tests, `CELERY_TASK_ALWAYS_EAGER = True` executes tasks synchronously — no broker needed.
- Timer tasks are idempotent: they re-check the database with `select_for_update()` and skip orders that have already transitioned.
- If Celery is down, passive transitions still work (check-on-read), but active deadlines are delayed until Celery recovers.
- The beat schedule intervals (2–5 min) mean deadlines fire within that window of their actual expiry, not exactly on time.

## Addendum — deadline policy locality

Durations, due-querysets, and enforcement live in `apps/orders/deadline_policy.py`. Celery tasks and `complete_expired_orders` are thin adapters. Changing a timeout (e.g. seller-ack 30m) is one module edit — not a hunt across `tasks.py`, `models.mark_as_paid`, and `place_order`.

