# 0015. Frontend is a testing shell, not a product module to deepen

## Status

Accepted

## Context

`frontend/` is a thin Vite + React client used for click-through smoke of the backend API (poll, Fake pay, manual Order actions). Architecture reviews and product-shaped PRDs have repeatedly treated it as a surface to deepen: Order lifecycle UI modules, schema-driven publish forms, feature-layer extraction, WebSocket-first UX.

Phase E and the beta runbook already call it a **test harness**, not private-beta UI. Managers operate in Django Admin; real buyers/sellers are not expected to use this React app as product.

Deepening a throwaway shell fails the deletion test: complexity does not reappear across real product callers — it only pads the harness.

## Decision

- **`frontend/` is a testing shell** (API harness), not a product module.
- Do **not** propose architecture deepenings aimed at the React app: lifecycle feature modules, adaptive publish forms, FE state-machine locality, component-library polish, or treating pages as deep domain modules.
- Backend modules remain the place for depth (Order lifecycle, Listing occupancy, Settlement, publish schema, money-in, etc.). The shell may stay shallow: thin HTTP calls, hard-coded empty `attributes`, role×status buttons that mirror the API for humans testing.
- When a real product client exists, that is a **new** decision (new ADR / PRD). Until then, ignore FE “shallowness” in architecture reviews.

## Consequences

- `/improve-codebase-architecture` and similar reviews skip FE deepening candidates unless this ADR is superseded.
- Seller publish schema, Order FSM, and occupancy work stay backend-first; optional FE updates are smoke-only, not design targets.
- Does not forbid tiny harness fixes (proxy, Fake pay button, broken route) — only “deepen the frontend as architecture.”
