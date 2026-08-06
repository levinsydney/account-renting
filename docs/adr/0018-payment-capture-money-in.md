# 0018. Payment capture (money-in) naming and boundary

## Status

Accepted

## Context

Inbound pay was split across `checkout`, `settle.py` (`mark_payment_succeeded` → `Order.mark_as_paid`), and listing side-effects on `order_paid`. The filename/error **settle** collided with **Settlement** (money-out, ADR 0014). Architecture candidate #6; grill 2026-08. Listing availability (ADR 0016) owns assert/mark rented; capture must not re-own listing take.

## Decision

- Domain name: **Payment capture** (money-in). **Settlement** remains money-out only.
- **Hard rename:** `apps/payments/services/settle.py` → **`payment_capture`** (module); `PaymentSettleError` → **`PaymentCaptureError`**. Do not use “settle” for inbound pay.
- **Checkout** stays create Payment + gateway client payload only.
- **Capture** owns Payment status; in one transaction: call Listing availability **`assert_free_for_pay`**, then **`Order.mark_as_paid`**, then mark Payment succeeded. Idempotent re-entry may re-call `mark_as_paid` for recovery (existing behavior).
- **`assert_free_for_pay`** is implemented once in Listing availability; **both** capture and `mark_as_paid` call it (tests/direct `mark_as_paid` stay safe).
- Listing **`on_paid`** (rented, supersede siblings, release hold) stays on **`order_paid`** signal adapters — capture does not call `on_paid`.
- **`simulate_pay`** and legacy one-shot pay remain thin adapters over create + capture; preferred path is create + webhook → capture. No second pay policy.

## Consequences

- ADR 0014 unchanged: Settlement does not absorb capture.
- Implement after or with Listing availability so `assert_free_for_pay` exists; until then, capture still calls `mark_as_paid` (which will gain the assert).
- Docs and code review should reject new “settle payment” language for money-in.
