# 0014. Settlement module for money-out

## Status

Accepted

## Context

Phase B/C put money-out across `disbursements.py`, `execute_disbursement.py`, and `payments/receivers.py`. Payments branched on `Order.ForceCancelReason` and owned when an Order became `refunded`. Architecture review candidate #4: deepen Settlement so money-out has one interface and Orders own blame → money intent.

## Decision

- **Settlement** is money-out only: queue on complete / force-cancel, Manager execute/reject, mark `refunded` when all buyer-bound disbursements are executed. Checkout and payment succeed stay separate.
- **Force-cancel reason** remains blame on Order. Order maps reason → **settlement recipe** (`full_refund_to_buyer` | `cancellation_payout_to_seller`) and emits both `reason` and `recipe` on `order_force_cancelled`. Settlement branches on **recipe** only.
- Django signals remain the seam; receivers are thin adapters into Settlement.
- Public names: `on_order_completed`, `on_order_force_cancelled`, `execute`, `reject` in `apps/payments/services/settlement.py`. Hard-cut old `ensure_*` / `approve_and_execute_disbursement` names.

## Consequences

- New force-cancel reasons only need an Order-side recipe mapping entry if they reuse an existing recipe.
- Payments still loads Order rows for snapshot amounts and Payment lookup; it does not interpret blame codes.
- ADR 0011 (reason enum + money paths) still holds; this ADR separates *blame* from *recipe* at the module seam.
