# 01 — Project boots with Django + DRF

**What to build:** A developer can clone the repo, install deps, migrate, and run the server so `/api/v1/` is reachable (e.g. a trivial health or version response). App packages exist as shells: users, catalog, listings, orders, dashboard (manager-only later), optional common. Short README: how to run.

**Blocked by:** None — can start immediately.

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md`, `CONTEXT.md`

- [x] Django + DRF project runs locally (SQLite OK)
- [x] `/api/v1/` URL namespace mounted
- [x] App shells registered per PRD layout (no god-app)
- [x] README documents install / migrate / run
- [x] At least one automated smoke test or check that the project loads
