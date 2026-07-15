# 03 — Catalog: games, service types, offerings

**What to build:** Manager maintains catalog data in Django Admin (Game, ServiceType, Game–service offering). Seed loads 三角洲行动 × account_rental via fixture (e.g. `delta_force.json`). API can list games, service types, and active offerings for sellers. Games are **rows**, not per-game code packages.

**Blocked by:** 01 — Project boots with Django + DRF

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §6.1, ADR 0007

- [x] Models: Game, ServiceType, Offering (M:N junction) with enable/disable
- [x] Django Admin CRUD for all three
- [x] Fixture seed: 三角洲行动 + account_rental + one active offering
- [x] `GET` games, service-types, active offerings under `/api/v1/`
- [x] No `apps/catalog/games/<name>/` packages — fixture/Admin only for new games
- [x] Tests: seed loadable; offerings list returns the seeded offering
