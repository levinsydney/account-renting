# 0006. Phase A backend: Django + Django REST Framework

## Status

Accepted

## Context

Need a backend that supports a future H5 client, Django Admin for Manager, and later real payments.

## Decision

Phase A backend is **Django + Django REST Framework**. Manager operations use **Django Admin** (not a custom manager SPA in Phase A).

## Consequences

API-first listings/orders; Admin for approve listing and force-cancel. Frontend may be separate; Phase A can be API + Admin only if desired.
