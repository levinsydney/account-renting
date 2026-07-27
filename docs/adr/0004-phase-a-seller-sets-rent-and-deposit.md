# 0004. Phase A: Seller manually sets rent and deposit

## Status

Accepted

## Context

Auto-calculated rent (e.g. 6-factor 哈夫币) is valuable later but dominates design and implementation cost.

## Decision

In Phase A, the Seller enters **rent** and **deposit** as plain amounts. No game-stat pricing engine.

## Consequences

Pricing algorithms are deferred (Phase B or later). Listing create stays a simple form + validation.
