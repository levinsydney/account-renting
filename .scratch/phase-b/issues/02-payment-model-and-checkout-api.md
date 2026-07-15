# 02 — Payment model + checkout API + webhook → paid

**What to build:** `Payment` model linked to Order. `POST /orders/{id}/payments/` creates payment via gateway. Fake webhook (or simulate endpoint) marks payment succeeded and runs **same side effects as Phase A sim-pay** (order paid, ends_at, listing rented, sibling pendings cancelled). Idempotent on external/payment id. Phase A `POST …/pay/` either removed or delegated to Fake in DEBUG only (document).

**Blocked by:** 01 — Payment gateway interface + Fake adapter

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §2, §5, §6

- [x] Payment model + migration
- [x] Create payment API for pending order (buyer only)
- [x] Webhook/simulate success → paid side effects (reuse/refactor sim-pay service)
- [x] Idempotent double webhook
- [x] First-pay-wins still holds
- [x] Tests
