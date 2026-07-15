# 05 — Order place + buyer cancel while pending

**What to build:** Buyer places an Order on an **active** Listing → `pending`. Can view own orders (as buyer and later seller). Buyer may cancel only while `pending`. Cannot order own Listing. Multiple pendings on one Listing allowed.

**Blocked by:** 04 — Listing create → Manager approve → browse

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-a.md` §5.2

- [x] `POST` order with listing_id → `pending`; snapshot rent, deposit, rental_days from Listing
- [x] Reject order on own listing
- [x] Reject order if listing not `active`
- [x] `GET` order detail (participant only); list mine (buyer and/or seller filter)
- [x] Buyer `cancel` only from `pending` → `cancelled`
- [x] Tests for happy place, own-listing reject, cancel-from-pending only
