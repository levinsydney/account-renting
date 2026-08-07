# 0019. Inbound payment / outbound disbursement naming

## Status

Accepted

## Context

[ADR 0014](0014-settlement-module-money-out.md) defined the **money-out** module boundary; [ADR 0018](0018-payment-capture-money-in.md) defined the **money-in** boundary. Those decisions remain. Early names (**Settlement**, **Payment capture**, **settlement recipe**) still collapsed into everyday “settle/capture a payment,” so agents and humans mixed directions.

This ADR is **naming only**. It does not change who owns checkout, mark-paid, Disbursement queue/execute, or force-cancel recipes.

## Decision

Live ubiquitous language and modules:

| Role | Live name | Module / type |
|------|-----------|----------------|
| Money-in | **Inbound payment** | `apps.payments.services.inbound_payment`, `InboundPaymentError` |
| Money-out | **Outbound disbursement** | `apps.payments.services.outbound_disbursement`, `OutboundDisbursementError` |
| Force-cancel money intent | **Disbursement recipe** | `apps.orders.disbursement_recipes`, `DisbursementRecipe`, `disbursement_recipe_for_force_cancel_reason` |

Retired names (do not use in new code/docs): Settlement, settlement recipe, payment capture, `payment_capture`, `settlement`, `settlement_recipes`, `PaymentCaptureError`, `SettlementError`, `SettlementRecipe`.

Public function names stay: `mark_payment_succeeded`, `on_order_completed`, `on_order_force_cancelled`, `execute`, `reject`.

Recipe **string values** unchanged (`full_refund_to_buyer`, `cancellation_payout_to_seller`).

ADR filenames `0014-settlement-…` and `0018-payment-capture-…` are stable link slugs only; their bodies use live names.

## Consequences

- Import of old module paths must fail (guarded by tests).
- Read **0014 / 0018** for *boundaries and ownership*; read **this ADR** for *what to call them*.
- GLOSSARY / CONTEXT / agent money docs use the live terms.
- Older PRDs / `backend.md` may still say Settlement — treat as historical product prose unless rewritten.
