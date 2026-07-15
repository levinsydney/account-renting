# 04 — Listing create → Manager approve → browse

**What to build:** Seller creates a Listing (fixed fields: title, description, rent, deposit, rental_days, offering). It starts `pending_review`. Manager approves or rejects in Django Admin. Buyers can browse `active` listings; Seller can list their own.

**Blocked by:** 02 — User can sign in and call “me”; 03 — Catalog: games, service types, offerings

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §5.1, §6.2, §7 Listings

- [x] `POST` listing as authenticated user → status `pending_review`
- [x] Offering must be active and account_rental (Phase A)
- [x] Manager Admin: approve → `active`; reject → `rejected`
- [x] Public/list API shows `active` listings (detail by id)
- [x] Seller can list own listings (`mine`)
- [x] Validation: rent > 0, deposit ≥ 0, rental_days ≥ 1
- [x] Tests: create → approve → appears in public list; unapproved not orderable/listed as active
