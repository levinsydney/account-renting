# 0009. Phase C scope: core rental lifecycle

## Status

Accepted

## Context

Phase A proved the rental shape with a 5-state toy FSM and simulated money. Phase B added real payment architecture (gateway abstraction, disbursements, wallet). But the rental lifecycle itself remained a stub — no seller acknowledgement step, no login QR relay, no asset verification window, no auto-confirm for unresponsive parties, no honest `refunded` terminal state, and no pricing structure (commission, handling fee, deposit bounds).

## Decision

Phase C expands the Order FSM from 5 toy states to 8 production states, completing the rental lifecycle from payment through refund. The scope is deliberately focused on the **domain heart** — the rental flow itself — and excludes infrastructure (auth, KYC, notifications, wallet withdrawals, real gateway adapters) and advanced features (overtime deposit deduction, dispute sub-FSM, 6-factor rent calculation).

Key additions:
- **Pricing structure**: per-Offering commission and handling fee rates, snapshotted on Order at placement. Deposit bounded to [1×, 5×] rent.
- **FSM expansion**: `login_pushed`, `asset_verification`, `active_rental` (renamed from `active`), `refunded`.
- **Login QR relay**: backend-mediated image upload, order-scoped.
- **Force-cancel reason enum**: 6 fixed codes with deterministic money paths.
- **Refunded terminal state**: auto-transitioned after buyer-bound disbursements execute.
- **Celery active timers**: 4 beat tasks for deadline enforcement.
- **Safety rails**: ListingReservation + concurrency caps.

## Consequences

- The happy path is now: `pending → paid → login_pushed → asset_verification → active_rental → completed → refunded`.
- Existing orders in `active` status are migrated to `active_rental` via data migration.
- `confirm_login` entry condition changes from `PAID` to `LOGIN_PUSHED` — existing paid orders need seller ack before login confirm.
- Commission and handling fee rates are invisible to users; only amounts are visible where relevant.
- Force-cancel with `other` is rejected — money paths are never ambiguous.
- `refunded` only appears after buyer money is actually returned, not at cancellation time.
