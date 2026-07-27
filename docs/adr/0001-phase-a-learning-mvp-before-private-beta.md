# 0001. Ship Learning MVP (Phase A) before private beta (Phase B)

## Status

Accepted

## Context

Prior PRDs mixed demo, private-beta, and production-shaped scope in one document, which made the product unreadable and hard to implement. We need a clear delivery order.

## Decision

Build **Phase A — Learning MVP** first (simulated money, thin end-to-end rental flow). Build **Phase B — private beta** only after Phase A works (real/sandbox payments, deposits, manager ops for invited users).

## Consequences

- Phase A PRD must stay small; anything only needed for real money or heavy ops is Phase B.
- Prior `backend.md` / `backend-phase1.md` are reference only; they do not define Phase A scope.
- Language: use “Phase A” / “Phase B”, not overloaded “Phase 1/2” from older docs unless we deliberately remap later.
