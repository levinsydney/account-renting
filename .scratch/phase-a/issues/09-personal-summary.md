# 09 — Personal summary API

**What to build:** Logged-in User can `GET` a **personal** home summary (我的): counts of their active listings, open orders as buyer, open orders as seller, balance placeholder `0`. Naming uses **personal** or **me** — never `/dashboard/` for ordinary users. Dashboard remains Manager system monitor only (Admin is enough in Phase A; no Manager dashboard API required in this ticket).

**Blocked by:** 04 — Listing create → Manager approve → browse; 05 — Order place + buyer cancel while pending

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §7 Personal; `CONTEXT.md` Personal vs Dashboard

- [x] Endpoint e.g. `GET /api/v1/personal/summary/` or `GET /api/v1/me/summary/`
- [x] Authenticated only; always scoped to `request.user` (no user id in path)
- [x] Returns listing/order counts (and balance `0` placeholder)
- [x] Path must not live under `/dashboard/`
- [x] Tests: counts match seeded listings/orders for that user
