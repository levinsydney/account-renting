# 03 — Disbursement model + User.balance + Admin queue

**What to build:** `Disbursement` (type, amount, user, order, state). `User.balance` Decimal ≥ 0 (custom user or profile — prefer extending via profile/OneToOne if stock User, or add field carefully). Django Admin list/filter for pending_approval. No auto-execute yet.

**Blocked by:** 02 — Payment model + checkout API + webhook → paid

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §3–4

- [x] Disbursement model + states
- [x] User balance field/model
- [x] Admin CRUD/list for disbursements
- [x] Tests for model constraints
