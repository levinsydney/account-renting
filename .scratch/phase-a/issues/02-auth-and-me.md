# 02 — User can sign in and call “me”

**What to build:** A person can authenticate and call `GET` current-user (“me”). Manager access for Django Admin works via staff/superuser (or explicit manager flag). Same User may later act as Seller and Buyer.

**Blocked by:** 01 — Project boots with Django + DRF

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §2, §7 Auth

- [x] Create/login path suitable for Learning MVP (simple username/password or stub — document choice in README)
- [x] Authenticated `GET` current user (e.g. `/api/v1/me/` or `/api/v1/users/me/`)
- [x] Unauthenticated access to protected routes is rejected
- [x] Staff/superuser (Manager) can log into Django Admin
- [x] Tests cover auth success and “me” for authenticated user
