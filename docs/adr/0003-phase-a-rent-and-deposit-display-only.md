# 0003. Phase A models rent + deposit as display amounts; payment is simulated

## Status

Accepted

## Context

Deposit is central to the product idea, but full escrow, refund, forfeit, and commission logic made prior PRDs huge. Phase A only needs to learn the rental flow.

## Decision

- Listing/Order carry **rent** and **deposit** (¥).
- Simulated pay total = rent + deposit.
- Phase A does **not** implement real gateway charge, deposit hold/refund/forfeit, handling fee, or commission.

## Consequences

- Phase B will introduce real rails and money movement rules without throwing away rent/deposit fields.
- PRD must not specify disbursement queues or overtime deposit ladders for Phase A.
