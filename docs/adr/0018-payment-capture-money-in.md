# 0018. Inbound payment (money-in) boundary

**Filename** keeps the original “payment-capture” slug for stable links. Live name: **inbound payment** ([ADR 0019](0019-inbound-payment-outbound-disbursement-naming.md)).

## Status

Accepted (boundaries). Naming refined by ADR 0019.

## Context

Inbound pay was split across `checkout`, a misnamed `settle.py` (`mark_payment_succeeded` → `Order.mark_as_paid`), and listing side-effects on `order_paid`. The filename/error **settle** collided with money-out (then called Settlement, ADR 0014). Architecture candidate #6; grill 2026-08.

Listing availability ([ADR 0016](0016-listing-availability.md)) owns assert-free-for-pay and mark-rented; money-in must not re-own listing take.

The first hard rename used **Payment capture** / `payment_capture`. ADR 0019 renames to **inbound payment** / `inbound_payment` so direction is explicit and “capture” does not sound like money-out.

## Decision

- Domain name: **Inbound payment** (money-in). **Outbound disbursement** remains money-out only ([ADR 0014](0014-settlement-module-money-out.md)).
- Module: `apps/payments/services/inbound_payment.py`; error type: `InboundPaymentError`. Do **not** use “settle”, “Settlement”, or “payment capture” for live money-in language.
- **Checkout** stays create Payment + gateway client payload only.
- **Inbound payment** owns Payment status transition to succeeded; in one transaction: Listing availability **`assert_free_for_pay`**, then **`Order.mark_as_paid`**, then mark Payment succeeded. Idempotent re-entry may re-call `mark_as_paid` for recovery.
- **`assert_free_for_pay`** is implemented once in Listing availability; **both** inbound payment and `mark_as_paid` call it (tests / direct `mark_as_paid` stay safe).
- Listing **`on_paid`** (rented, supersede siblings, release hold) stays on **`order_paid`** signal adapters — inbound payment does not call `on_paid`.
- **`simulate_pay`** and legacy one-shot pay remain thin adapters over create + inbound confirm; preferred path is create + webhook → inbound payment. No second pay policy.

## Consequences

- ADR 0014 unchanged in boundary: outbound disbursement does not absorb inbound payment.
- Docs and code review reject “settle payment” / Settlement / payment capture as names for money-in.
- Live UL: **Inbound payment** / **Checkout** / **Payment** — see [ADR 0019](0019-inbound-payment-outbound-disbursement-naming.md) and GLOSSARY.
