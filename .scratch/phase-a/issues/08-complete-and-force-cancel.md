# 08 — Rental completes + Manager force-cancel

**What to build:** When `ends_at` has passed, Order becomes `completed` and Listing returns to `active` (if not archived/rejected). Manager can force-cancel a `paid` or `active` Order from Django Admin → `cancelled` and listing freed. Timer may be a management command, scheduled job, or check-on-read — no Celery required for Phase A.

**Blocked by:** 06 — Simulated pay + first-pay-wins

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §5.1–5.2, §8 Admin

- [x] Path from paid/active to `completed` when `now >= ends_at`
- [x] On complete, listing becomes `active` again when appropriate
- [x] Manager Admin force-cancel on `paid` or `active` → order `cancelled`, listing freed
- [x] Buyer cannot cancel after `paid` (still Manager-only)
- [x] Tests with frozen time or short duration for complete; force-cancel frees listing
