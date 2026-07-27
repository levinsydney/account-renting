# 0007. Phase A: Admin CRUD for catalog; fixed listing fields; REST dashboard only

## Status

Accepted

## Context

We want games and service types as a many-to-many data matrix Managers can maintain, without building a full multi-service platform or dynamic attribute designer in the Learning MVP. We also want dashboard-style reads without real-time infrastructure.

## Decision

1. **Catalog:** `Game`, `ServiceType`, and Game–service **offering** (M:N junction) are real models. Manager **CRUD in Django Admin**. Seed at least 三角洲行动 × account rental. Order **behavior** in Phase A is account rental only; new service types do not get new lifecycles without later code.
2. **Listing fields:** Phase A uses a **fixed** set: title, description, rent, deposit, rental_days, offering FK (+ seller). No Admin schema builder, no jsonschema attribute engine.
3. **Personal vs dashboard:** User home summary uses **personal** / **me** APIs. **Dashboard** means Manager system monitoring only (optional REST or Admin). Clients poll/refresh. **No** WebSocket/SSE in Phase A.

## Consequences

- Adding another **game** that still uses account rental can be mostly data + Admin.
- Adding 陪玩 / trading as real products still needs code later.
- Dynamic per-game listing attributes are explicitly deferred.
- Do not name buyer/seller home routes under `/dashboard/`.
- Real-time push is deferred; polling is enough for Learning MVP.
