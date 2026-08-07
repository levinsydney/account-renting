# 0016. Listing availability module

## Status

Accepted

## Context

Listing hold (`ListingReservation`), `active`/`rented`, and first-pay sibling eviction were split across `place_order`, `Order.mark_as_paid`, listings signal receivers (including bulk `Order` status updates), and deadline/timer paths. Architecture review: deepen as one module. Grill (2026-08): scope, home, seams, and cancel transitions.

## Decision

- **Name:** **Listing availability** (not “occupancy”). Lives in the **listings** app.
- **Scope:** hold claim/release/expire; Listing `active` ↔ `rented`; first-pay sibling eviction. **Out:** Buyer concurrency caps, outbound disbursement (ADR 0014), full Order FSM, frontend (ADR 0015).
- **Call style (hybrid):**
  - **Direct** from Order intake/pay in the same DB transaction: `claim` on place; `assert_free_for_pay` from `mark_as_paid`.
  - **Signals** for aftermath: thin adapters on `order_paid`, `order_cancelled`, `order_completed`, `order_force_cancelled` → `on_paid` / `on_cancelled` / `on_released`.
- **Sibling pendings:** real Order transition **`cancel_superseded`**, never bulk `.update(status=cancelled)`.
- **Expired holds:** mutation in availability (`expire_hold`); deadline_policy / Celery only schedule or call. Reservation **duration** stays in deadline_policy (ADR 0010). Pending ends via **`cancel_hold_expired`**, not superseded and not buyer cancel.
- **`order_cancelled`** carries required **`source`**: `buyer` | `superseded` | `hold_expired`.
- **Release Listing:** on complete or force-cancel, if `rented` → `active` (no defensive multi-order scan).
- **Public ops (conceptual):** claim, assert_free_for_pay, on_paid, on_cancelled, on_released, expire_hold.

## Consequences

- listings may call Order system-cancel methods; it must not reimplement cancel policy.
- Tests that assumed bulk sibling cancel must use real transitions + signal source.
- Future architecture reviews should not re-split hold/rented/first-pay across orders vs listings without superseding this ADR.
