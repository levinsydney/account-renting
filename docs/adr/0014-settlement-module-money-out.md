# 0014. Outbound disbursement module for money-out

**Filename** keeps the original “settlement” slug for stable links. Live name: **outbound disbursement** ([ADR 0019](0019-inbound-payment-outbound-disbursement-naming.md)).

## Status

Accepted (boundaries). Naming refined by ADR 0019.

## Context

Phase B/C spread money-out across `disbursements.py`, `execute_disbursement.py`, and `payments/receivers.py`. The payments package branched on `Order.ForceCancelReason` and owned when an Order became `refunded`. Architecture review candidate #4: deepen money-out into one interface, and keep blame → money intent on Order.

Early drafts called this module **Settlement**. That word still collides with everyday “settle a payment” (money-in). ADR 0019 renames the module to **outbound disbursement** without changing the seam below.

## Decision

- **Outbound disbursement** is **money-out only**: queue Disbursements on complete / force-cancel, Manager execute/reject, mark Order `refunded` when all buyer-bound disbursements are executed.
- **Checkout** and **inbound payment** (mark Payment succeeded → Order `paid`) stay **out** of this module ([ADR 0018](0018-payment-capture-money-in.md)).
- **Force-cancel reason** remains blame/audit on Order. Order maps reason → **disbursement recipe** (`full_refund_to_buyer` | `cancellation_payout_to_seller`) and emits both `reason` and `recipe` on `order_force_cancelled`. Outbound disbursement branches on **recipe only** — never re-interprets blame.
- Django signals remain the cross-app seam; payments receivers are thin adapters into outbound disbursement.
- Public functions: `on_order_completed`, `on_order_force_cancelled`, `execute`, `reject` in `apps/payments/services/outbound_disbursement.py`.
- Hard-cut legacy names such as `ensure_*` / `approve_and_execute_disbursement` (historical cleanup still holds).

## Consequences

- New force-cancel reasons only need an Order-side recipe mapping entry when they reuse an existing recipe (`apps.orders.disbursement_recipes`).
- Outbound disbursement may load Order rows for snapshot amounts and the succeeded Payment; it must not interpret force-cancel reason strings as money policy.
- ADR 0011 (reason enum + money paths) still holds; this ADR is the module seam that separates *blame* from *recipe*.
- Live UL: **Outbound disbursement** / **Disbursement** / **Disbursement recipe** — not Settlement / settlement recipe ([ADR 0019](0019-inbound-payment-outbound-disbursement-naming.md), GLOSSARY).
