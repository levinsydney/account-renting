# 0012. Offering is Manager-only; seller publish uses Game + hall

- **Status**: Accepted
- **Date**: 2026-07-30

## Context

Sellers think in **halls** (account rental) and **Games**. The domain model needs a Game × ServiceType junction for availability and rates (`Offering`). Exposing `offering_id` as the primary seller create field leaks Manager vocabulary and blocks multi-hall UX.

## Decision

1. **Offering** remains the internal FK on Listing and the Admin matrix (active flags, commission/handling rates, optional schema override).
2. Seller publish uses **`game_id` + `service_type` (hall code)**; the system **resolves** the active Offering or rejects.
3. Public “games available for a hall” uses catalog reads filtered by service type, not a seller Offering picker.
4. `offering_id` on create may exist only as a short-lived deprecated bridge.

## Consequences

- Multi-game rental onboarding stays Admin data for matrix rows.
- Clients must stop treating Offering as the primary product noun for publish.
- Companion and other halls use the same resolve pattern with a different ServiceType code; Order FSM per hall remains a separate code decision.
