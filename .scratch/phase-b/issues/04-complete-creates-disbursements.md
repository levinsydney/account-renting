# 04 — Complete rental creates deposit_refund + seller_payout

**What to build:** When order completes (existing timer/check-on-read/command), create two Disbursements in `pending_approval`: deposit → buyer refund type; rent → seller_payout. Do not auto-execute. Idempotent if complete runs twice.

**Blocked by:** 03 — Disbursement model + User.balance + Admin queue

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §3.2, §6

- [x] Hook into complete path
- [x] Creates both disbursement types once
- [x] Tests
