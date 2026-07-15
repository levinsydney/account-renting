# 05 — Force-cancel creates full_refund Disbursement

**What to build:** Manager force-cancel on paid/active still cancels order + frees listing; if successful Payment exists, create `full_refund` (rent+deposit) Disbursement `pending_approval`.

**Blocked by:** 03 — Disbursement model + User.balance + Admin queue

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §3.2, §6

- [x] Force-cancel creates full_refund when payment succeeded
- [x] No disbursement if never paid
- [x] Tests
