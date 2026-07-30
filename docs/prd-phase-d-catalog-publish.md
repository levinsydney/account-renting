# PRD — Phase D: Catalog matrix & multi-hall publish schemas

| Field | Detail |
|---|---|
| Version | 1.0 |
| Date | 2026-07-30 |
| Status | **Ready for agent** |
| Builds on | [prd-phase-a.md](./prd-phase-a.md), [prd-phase-b.md](./prd-phase-b.md), [prd-phase-c.md](./prd-phase-c.md), Phase A–C code |
| Glossary | [CONTEXT.md](../CONTEXT.md), [GLOSSARY.md](../GLOSSARY.md) |
| Decisions | Prefer new ADR(s) under `docs/adr/` when implementing (Offering Manager-only; schema merge rules) |
| Explicitly not | [backend.md](../backend.md), [backend-phase1.md](../backend-phase1.md) — reference only; this file wins for Phase D catalog/publish |
| Primary test seam | `create_listing` application service (resolve hall + game → Offering, validate schema, persist Listing) |

---

## Problem Statement

Phases A–C shipped a working rental Order lifecycle and money rails, but **catalog and publish** are still Learning-MVP shaped:

1. Sellers must pick an **Offering** (or `offering_id`) — a Manager/platform concept. Sellers think in **hall** (account rental today; companion later) and **Game**, not “game × service junction.”
2. **Listing fields are fixed** (title, description, rent, deposit, rental_days). Different games need different account parameters (e.g. 哈夫币, rank, skins). Different **service types / halls** need different publish pages and fields (rental vs future companion).
3. Managers can CRUD Game / ServiceType / Offering and stash free-form `attributes` JSON on Game/ServiceType, but there is **no effective publish schema**, no validation of seller-supplied attributes, and no seller-facing “games available for this hall” contract.

Until this is fixed, multi-game and multi-hall growth stays hard-coded in clients, Offering leaks into product language, and Manager cannot configure publish fields as data.

---

## Solution

Treat catalog configuration as **data** with a clear audience split:

- **Manager (Admin):** maintain the **Game × ServiceType matrix** (`Offering` rows, active flags, commission/handling rates), and maintain **publish field schemas** for services and games (and optional per-pair overrides).
- **Seller:** enters a **hall** (ServiceType code, e.g. `account_rental`), chooses a **Game** that is available in that hall, receives the **effective publish schema**, fills common + dynamic fields, submits a Listing. Never names or selects an “Offering.”
- **System:** resolves `(hall, game)` → active Offering, merges schemas, validates payload, stores listing with `offering` FK internally and `attributes` for dynamic values; rental money columns remain typed for account rental.

Order payment/FSM from Phase C is unchanged for account rental. Companion hall may gain **publish** support as data; **order behavior** for non-rental services remains a future code change (out of this PRD’s runtime promises).

---

## User Stories

### Manager — matrix & availability

1. As a Manager, I want to enable or disable which Games are available for **account rental**, so that only approved titles appear in the rental hall.
2. As a Manager, I want to enable or disable which Service types are available for a given Game, so that a game can offer rental now and companion later without code deploys for availability alone.
3. As a Manager, I want the single source of truth for “this game + this service is sellable” to be the Game–service **Offering** (active flags on Game, ServiceType, and Offering), so that staging is consistent.
4. As a Manager, I want to set commission and handling fee rates per Offering in Admin, so that economics stay per game×service and invisible to sellers (Phase C behavior retained).
5. As a Manager, I want Admin to remain the write surface for Offerings and schemas in this phase, so that we do not build a Manager SPA yet.

### Manager — dynamic fields

6. As a Manager, I want to configure a **base listing field schema** on a ServiceType (hall), so that all games in that hall share a common field structure.
7. As a Manager, I want to configure **game-level** listing field schema and/or option lists on a Game, so that 三角洲行动 can expose 哈夫币/skins while another game exposes different attributes.
8. As a Manager, I want optional **per-Offering schema overrides**, so that a specific game×service pair can require, hide, or specialize fields without changing every game or the whole hall.
9. As a Manager, I want field definitions to support at least string, text, integer, decimal, boolean, and enum (with options), so that common account metadata can be modeled without code.
10. As a Manager, I want schema edits to apply to **new** publishes without rewriting historical Listing rows, so that live listings stay stable.
11. As a Manager, I want invalid or empty schema documents to be rejectable or treated as “no extra attributes,” so that broken config fails closed on publish rather than accepting garbage.

### Seller — halls & publish

12. As a Seller, I want to publish from the **account rental hall** by choosing a Game (not an Offering), so that the product language matches how I think.
13. As a Seller, I want the system to only list Games that have an **active rental Offering**, so that I cannot publish into a disabled pair.
14. As a Seller, I want to fetch the **effective publish schema** for (hall, game) before filling the form, so that the page can adapt to the game I chose.
15. As a Seller, I want to submit title, description, rental money fields (rent, deposit, rental_days for account rental), and **attributes** matching the schema, so that buyers and Managers see account-specific facts.
16. As a Seller, I want clear validation errors when attributes miss required keys, have wrong types, or violate min/max/enum, so that I can fix the form without support.
17. As a Seller, I want deposit bounds [1×, 5×] rent and positive rent / rental_days ≥ 1 to still apply for account rental, so that Phase C money rules remain.
18. As a Seller, I want my Listing to enter **pending_review** after publish, so that Manager approval remains the gate to orderable inventory.
19. As a Seller, I want future **companion** (or other) halls to use the same resolve → schema → validate → create pattern with a different ServiceType code, so that multi-hall is one model not N codebases.
20. As a Seller, I never want to see or send `offering_id` as the primary publish identifier (migration may accept it temporarily as deprecated alias), so that Offering stays Manager-only language.

### Buyer & browse (read path)

21. As a Buyer, I want listing detail to show game identity and dynamic attributes (read-only), so that I can compare accounts.
22. As a Buyer, I want listing list/detail to present **game** (and service type name) without requiring me to understand Offerings, so that browse language stays product-facing.
23. As a Buyer, I want order placement to remain `listing_id` only, so that catalog changes do not alter Phase C order APIs.

### System & platform

24. As the system, I want `create_listing` to resolve `(service_type/hall, game_id)` to exactly one active Offering or fail, so that rates and matrix stay authoritative.
25. As the system, I want effective schema merge precedence **Offering override > Game > ServiceType**, so that pair-specific rules win over game defaults over hall defaults.
26. As the system, I want Listing to retain FK to Offering internally, so that Order snapshots of commission/handling rates at place_order stay correct.
27. As the system, I want Listing.attributes to store only seller-supplied dynamic values (not rates, not schema documents), so that instance data is separated from config.
28. As the system, I want account_rental money fields to remain first-class columns (rent, deposit, rental_days), so that Order pay total and disbursements need no schema engine.
29. As a Developer, I want Offering vocabulary in Admin, CONTEXT, and internal services, while public seller APIs speak hall/game, so that ubiquitous language stays dual-audience but not confused.
30. As a Developer, I want adding a new Game for account rental to be mostly Admin data (Offering + schemas) when the service type is already `account_rental`, so that multi-game onboarding stays data-driven for publish.
31. As a Developer, I want tests to lock behavior at `create_listing` (and thin API adapters), so that HTTP churn does not redefine domain rules.
32. As a Manager, I want to disable an Offering and have new publishes for that pair rejected, so that take-downs work without deleting history.
33. As a Seller, I want publish schema GET to 404 or 400 when the pair is inactive or missing, so that the UI does not show a form that cannot submit.
34. As the system, I want unknown attribute keys to be rejected (or stripped only if explicitly decided—default **reject**), so that schema stays the contract.
35. As the system, I want optional fields omitted from attributes to be allowed when not required, so that forms can be progressive.

---

## Implementation Decisions

### Domain & vocabulary

- **Offering** remains the internal Game × ServiceType junction (availability, rates, optional schema override). **Manager/Admin-only** product language.
- **Hall** (seller/product) = active **ServiceType** identified by `code` (e.g. `account_rental`). “Account-renting hall” is not a new model.
- **Seller publish identity:** `(service_type code | hall path, game_id)` → server resolves Offering. Do not require sellers to know Offering ids.
- Update CONTEXT / GLOSSARY: Listing attributes; publish schema; clarify Offering as Manager-facing; seller path uses Game + Service type/hall.

### Schema storage & merge

- Persist JSON **listing field schema** documents on:
  - **ServiceType** — base hall schema
  - **Game** — game-level fields and/or enum options
  - **Offering** — optional override (may be empty object)
- **Effective schema** for publish = merge by field `key` with precedence:  
  **Offering override > Game > ServiceType**
- Field definition minimum contract (conceptual):  
  `key`, `label`, `type` (`string` | `text` | `integer` | `decimal` | `boolean` | `enum`), `required` (bool), optional `options` (for enum), optional `min` / `max` for numeric/string length as applicable.
- No visual form-builder UI in this phase; Admin may edit JSON (or simple structured Admin widgets if cheap). Invalid JSON / invalid field defs fail validation when publishing or when saving Admin if practical.

### Listing model

- Add **`attributes`** JSONField on Listing (`default=dict`, blank), seller-provided instance values.
- Keep **rent, deposit, rental_days** as real columns for **account_rental** publishes (hybrid model). Phase C deposit bounds and Order snapshots unchanged.
- Non-rental service types may still create Listings only if product later allows; this PRD does not require companion order FSM. If companion publish is enabled as data-only, money columns may be unused or zero-policy must be explicit in implementation—prefer **reject publish for non-account_rental** until a follow-up PRD, unless schema + null money policy is defined. **Decision for this PRD:** primary supported hall is `account_rental`; other service types may receive schema config in Admin but **create_listing accepts only account_rental** unless a thin extension is trivial and tests cover it. Prefer documenting companion as “schema-ready, publish gate closed” to avoid rental-shaped abuse.

### create_listing (primary domain interface)

Extend / reshape the listing create service (still the single write seam):

- Inputs (conceptual): seller, **game_id**, **service_type code** (default/hall `account_rental`), title, description, rent, deposit, rental_days, **attributes** dict.
- Steps: load Game + ServiceType → find active Offering (game, service_type, all active flags) → compute effective schema → validate attributes against schema → validate rental money rules → create Listing(offering=…, attributes=…, status=pending_review).
- Deprecated: accepting bare `offering` / `offering_id` as primary; if kept for one release, resolve equivalently and document deprecation.
- Errors: domain validation errors with field keys suitable for API (`game_id`, `attributes.<key>`, `deposit`, etc.).

### Read APIs (adapters; not the test focus)

- **Games for hall:** list Games that have an active Offering for the given service type code (seller publish picker).
- **Publish schema:** GET effective schema for `(service_type, game_id)` — same merge rules as create; 400/404 if pair inactive.
- **Listing serializers:** expose nested **game** (and service type display) for buyers; expose **attributes** read-only on detail; avoid requiring clients to send or display “offering” as the main concept (offering id may remain internal/read-only if needed for debug—prefer omit from seller create body).
- Existing `GET /offerings/` may remain for debug/Admin tooling or be narrowed; **seller publish path must not depend on it**.

### Admin

- Game, ServiceType, Offering Admin: edit schemas / overrides; keep rates on Offering.
- Listing Admin: show attributes for review when approving.

### Frontend

- Thin client update is **follow-on**: hall → pick game → fetch schema → submit `game_id` + attributes. Not required to block backend merge if API contracts are met; optional same PR if cheap.

### Non-goals in implementation

- No change to Order FSM, payments, disbursements, timers, or reservation rules except reading listing/offering as today.
- No live form-builder product, no jsonschema standard mandate (simple internal field-def list is enough).
- No rename of DB table `Offering` required.

---

## Testing Decisions

### What makes a good test

- Assert **observable domain outcomes**: which Listing is created, which Offering is linked, attributes stored, validation errors raised, inactive matrix pairs rejected.
- Prefer calling **`create_listing`** (and pure schema-merge/validate helpers if extracted) over brittle Admin or UI tests.
- Do not assert internal merge algorithm step-by-step if the effective schema + validate outcome is covered; do assert **precedence** with fixtures where Game and Offering both define the same key.
- API tests optional and thin: map HTTP body → service; not a second business-rule home.

### Primary seam (locked)

**`create_listing` application service** — single write seam for publish correctness.

### Modules under test

- Listings create service (and any small catalog “resolve offering / effective schema / validate attributes” helpers it owns or calls).
- Listing model persistence of `attributes`.
- Optional: catalog selectors for “games available for service type.”

### Prior art

- Existing listing create tests (deposit bounds, inactive offering).
- `place_order` tests for resolve-and-snapshot patterns.
- Catalog `setup_game` / `verify_catalog` for matrix data setup in fixtures.

### Representative cases

- Happy path: active rental Offering + schema with required int field → Listing pending_review with attributes and money columns.
- Merge precedence: same key on ServiceType, Game, Offering → Offering wins.
- Inactive Offering / inactive Game / inactive ServiceType → reject.
- Missing required attribute / wrong type / invalid enum → reject with field error.
- Deposit out of [1×, 5×] rent → reject (Phase C).
- Unknown attribute key → reject (default).
- Seller cannot publish with only offering-less game (no row in matrix).

---

## Out of Scope

- Companion / non-rental **Order FSM**, pricing, or disbursements.
- Visual Manager form-builder UI; schema versioning migrations of old Listings.
- Renaming Offering in the database; removing Offering model.
- Seller-facing Offering management APIs.
- WebSockets, notifications, live WeChat/Alipay, withdraw/KYC, chat/CS.
- Dynamic attributes affecting pay total, commission, or deposit rules (money stays rent/deposit/handling).
- Per-game code packages or hard-coded game modules.
- Changing Manager listing approve/reject workflow beyond displaying attributes.
- Full OpenAPI redesign; guest marketing site polish.
- Frontend redesign beyond optional adapter to new create body (backend can ship first).

---

## Further Notes

- **CONTEXT.md / GLOSSARY.md** must be updated when implementing: Offering = Manager matrix + rates; seller hall + game; Listing.attributes; publish schema merge rule; remove “no listing attributes” Phase A limitation for this phase.
- **ADR suggested:** “Offering is Manager-only; seller publish uses ServiceType + Game” and “Composable listing schemas with Offering > Game > ServiceType precedence.”
- **Backward compatibility:** existing Listings without attributes → `{}`. Existing clients sending `offering_id` may be accepted as deprecated bridge for one milestone then removed.
- **Seed:** `delta_force` / setup_game should set a minimal ServiceType schema (or empty) and sample Game fields so publish-schema and create_listing demos work for 三角洲行动 × account_rental.
- **Safety:** schemas are Manager-trusted config; still validate types server-side; do not eval code from JSON.
- **Thin client:** after backend lands, rental hall publish should stop listing raw Offerings and use games-for-hall + publish-schema endpoints.
- Implementation order suggestion: (1) model fields + merge/validate helpers, (2) create_listing inputs, (3) read APIs, (4) Admin, (5) seed + CONTEXT, (6) optional frontend.

---

## Done when

- Manager can configure matrix (Offerings) and schemas in Admin for at least one game × account_rental.
- Seller can create a listing via **game + account_rental hall** without offering_id as the primary concept; attributes validated and stored.
- `create_listing` tests cover happy path, matrix rejection, schema validation, and merge precedence.
- Buyers can read attributes on listing detail; Phase C order/pay still works on new listings.
- CONTEXT/GLOSSARY (and README if needed) describe the dual vocabulary (Manager Offering vs seller hall/game).
