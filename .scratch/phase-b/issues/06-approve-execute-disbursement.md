# 06 — Manager approve/execute Disbursement

**What to build:** Admin action (and/or API) approve → execute: `deposit_refund`/`full_refund` call gateway.refund (Fake); `seller_payout` credit `User.balance` atomically. Reject with reason. Record executed_at / failure.

**Blocked by:** 04 — Complete creates disbursements; 05 — Force-cancel full_refund (can start after 03 if types exist — prefer after 04+05)

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §3.3

- [x] Approve executes correctly per type
- [x] Reject path
- [x] Balance never negative
- [x] Tests
