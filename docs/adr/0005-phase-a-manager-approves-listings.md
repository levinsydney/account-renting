# 0005. Phase A: Manager must approve a Listing before it is orderable

## Status

Accepted

## Context

Listings can go live automatically or after staff review. Review adds a step but matches marketplace safety and reuses the Manager role early.

## Decision

New Listings start in **pending_review**. Only after Manager approval do they become **active** and orderable.

## Consequences

Happy path includes a Manager action in Django Admin. Solo testing requires a Manager user (or second browser session). Auto-publish is not Phase A.
