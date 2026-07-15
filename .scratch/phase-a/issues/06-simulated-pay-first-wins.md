# 06 — Simulated pay + first-pay-wins

**What to build:** Buyer simulates pay on a `pending` Order → `paid`. Pay total is rent + deposit (display only; no gateway). Sets `paid_at` and `ends_at = paid_at + rental_days`. Listing becomes `rented`. Other `pending` Orders on the same Listing are auto-cancelled. First successful pay wins races.

**Blocked by:** 05 — Order place + buyer cancel while pending

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §5.2 Money, Concurrency, Clock

- [x] `POST …/pay/` (sim) only by buyer, only from `pending`
- [x] Order → `paid`; listing → `rented`
- [x] Sibling pendings on that listing → `cancelled`
- [x] Concurrent second pay fails or no-ops safely if already rented
- [x] `ends_at` set from paid time + rental_days (24h × days unless documented otherwise)
- [x] No real payment provider integration
- [x] Tests: first pay wins; second pending cancelled; ends_at set
