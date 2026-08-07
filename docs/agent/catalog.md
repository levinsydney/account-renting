# Catalog & listings publish

Load when working on Game / ServiceType / Offering / publish schema / listing create.

## Bounded context

**Catalog** owns the matrix and resolve rules. **Listings** consume them.

| Term | Role |
|------|------|
| **Game** | Playable title as data (not a per-game codebase) |
| **Service type** | Kind of marketplace service (`account_rental`, …) |
| **Hall** | Seller/product word for a service type **code** |
| **Offering** | Manager-only Game × ServiceType junction (rates, active flag, optional schema override) |
| **Publish schema** | Field defs merged **Offering override > Game > ServiceType** (later wins by field `key`) |

Sellers publish with **Hall + Game**. They do **not** pick `offering_id` as the primary UX key. API/services call catalog **offering resolve**.

## Listing core vs attributes

- **Common rental core**: title, description, rent, deposit, rental_days, seller, offering FK.
- **Dynamic bag**: `attributes` JSON validated against the effective publish schema. Empty schema → no extra attributes required.
- Do not stuff pay/commission math into attributes.

## Listing status (supply)

`pending_review` → `active` → `rented` (also `rejected`, `archived`).

Manager approves before orderable. **Rented** is driven by listing availability when an Order is paid (not by sellers toggling casually).

## Ops commands

```bash
# Idempotent Game + Offering rows
python manage.py setup_game --slug "game_slug" --name "Game Name" --service-types account_rental

# Gap report: active games/service types should have coherent offerings
python manage.py verify_catalog

# Seed fixture used in dev/tests
python manage.py loaddata delta_force
```

Adding a **ServiceType** is primarily data (Admin + offerings). Listing fields remain rental-shaped until a future schema-per-service-type design — do not invent a parallel Listing model per service type without a PRD/ADR.

## Availability (related)

Short exclusive **ListingReservation** on place; rules live in `apps.listings.services.availability` (ADR 0016). Buyer concurrency caps (max pending/active orders) live in order placement policy, not availability.
