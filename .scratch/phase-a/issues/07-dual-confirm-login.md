# 07 — Dual confirm-login → active

**What to build:** After `paid`, Buyer and Seller each confirm login (API buttons; offline game login OK). When both have confirmed, Order becomes `active`. No auto-confirm of the other party.

**Blocked by:** 06 — Simulated pay + first-pay-wins

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §5.2 Login confirm

- [x] `POST …/confirm-login/` allowed for buyer or seller of the order when status is `paid`
- [x] Idempotent for the same party confirming twice
- [x] Order → `active` only after both parties confirmed
- [x] Non-participants cannot confirm
- [x] Tests: one-sided stays paid; both → active
