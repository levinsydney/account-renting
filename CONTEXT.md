# Account Renting

Domain language for a game-account rental marketplace. Glossary only — not a PRD or tech stack list.

## Language

### Delivery phases

**Learning MVP (Phase A)**:
The first shippable product: prove the rental shape with simulated money and a thin end-to-end flow. No real payment rails required.
_Avoid_: Phase 1 (overloaded with prior docs), production beta

**Private beta (Phase B)**:
Money-first private beta: real payment **rails shape** (gateway abstraction, payment records, webhooks, refunds) with **stub/fake adapters** until WeChat/Alipay production keys exist. After a successful charge, **money-out needs Manager approval**. Built on Phase A rental lifecycle.
_Avoid_: Calling this “MVP”; shipping chat/CS/QR/WebSocket as Phase B scope

### People

**User**:
A logged-in person on the platform. One User may act as Seller and as Buyer on different orders. Phase A does not model Guest as a separate product role (browse rules TBD).
_Avoid_: Account (ambiguous with game account), Customer

**Seller**:
A User who publishes a Listing for a game account they control and who acknowledges a rental Order.
_Avoid_: Owner, landlord

**Buyer**:
A User who places and pays for a rental Order on someone else’s Listing.
_Avoid_: Renter, tenant (unless we later need legal language)

**Manager**:
A staff User who operates the platform in Phase A via Django Admin (fix stuck state, approve listings if required). Not a separate CS role.
_Avoid_: Admin (overload with Django Admin the tool), CS, customer service

**CS (out of Phase A)**:
A future role that mediates login and disputes between Buyer and Seller. Not in Phase A.
_Avoid_: Treating Manager and CS as the same long-term (they may split in Phase B+)

### Core rental ideas

**Game**:
A playable title the platform can offer services for (e.g. 三角洲行动). Stored as **data** (rows), not a new code project per game.
_Avoid_: Hardcoding a single game name only in the frontend

**Service type**:
A kind of marketplace offering (e.g. **account rental**, later maybe companion/陪玩 or account trading). Stored as **data**. Different service types may need **different Order behavior** in code later.
_Avoid_: Service (alone — ambiguous), “battery” as a domain word; use **service type**

**Game–service offering** (junction):
Which service types are available for which games (many-to-many). Example: 三角洲行动 × account rental. A Listing is always for **one** offering (one game + one service type). Phase A: Manager **CRUD in Django Admin** (create/update/disable games, service types, and which pairs are offered).
_Avoid_: Assuming every new service type works with zero new code; schema builder UI in Phase A

**Offering configuration**:
Offering exists and is active or not; optional display name/notes. Attribute definitions (per-game and per-service-type) are configured via Django Admin — see **Attribute schema** below.
_Avoid_: Putting all config only in settings.py; full pricing engines (Phase B+)

**Listing fields**:
title, description, rent, deposit, rental_days, `attributes` (JSONField, default `{}`), plus FK to one Game–service offering (and Seller).

**Attribute schema**:
Admin-defined attributes scoped to a **Game** or a **ServiceType**, stored as `AttributeDefinition` rows in the catalog. A Listing inherits definitions from both its game and its service type (the union). Values are stored on the Listing as an `attributes` JSONField (e.g., `{"skin": "Golden Camo"}`).
- **Scope**: per-game (e.g., delta_force has "skin") or per-service-type (e.g., account_rental has "rental_terms"). Both scopes apply to a listing.
- **Value types**: string, integer, decimal, boolean.
- **Allowed values**: optional list on the definition — if non-empty, values must be in the list (enum-like); if empty, free-text.
- **Required**: `is_required` flag on the definition — missing required attributes are rejected at listing create.
- **Validation**: strict — unknown keys rejected, required enforced, type-checked, `allowed_values` enforced.
- **Admin-configurable**: Manager CRUDs definitions via Django Admin — no code change needed for new games or service types.
_Avoid_: jsonschema-driven dynamic form generation; per-listing custom field schemas (attributes are validated against Admin-defined definitions, not free-form)

**Personal API (Phase A)**:
Read-oriented REST for the **logged-in User’s own** home (“我的”): counts of their listings/orders, etc. Path language uses **personal** / **me**, not “dashboard.”
_Avoid_: Calling the user home panel a “dashboard”

**Dashboard API (Phase A)**:
**Manager-only** read APIs (or Admin views) for **system monitoring** — e.g. pending listings, open orders counts. Not for ordinary Users.
_Avoid_: Putting buyer/seller “我的” under `/dashboard/`; real-time WebSocket (poll/refresh only)

**Listing**:
A Seller-published offer under one **Game–service offering**, with price-related fields the platform displays.
_Avoid_: Product, post, ad

**Listing status (Phase A)**:
- **pending_review**: Seller has submitted; not orderable until a Manager approves.
- **active**: Manager-approved; Buyers may place an Order.
- **rented**: At least one Order on this Listing is **paid** or **active** (account is taken). Phase A: multiple **pending** Orders allowed; **first simulated pay wins**; other pendings on that Listing are **auto-cancelled**.
- **rejected** / **archived** (optional thin): Manager rejects, or Seller/Manager takes it off market.
_Avoid_: Full prior-PRD status soup in Phase A unless we explicitly add statuses later

**Order**:
A Buyer’s rental of one Listing through a lifecycle. One Order refers to one Listing.
_Avoid_: Booking, trade, transaction (transaction reserved for money movement later)

**Order status (Phase A)**:
- **pending**: Order placed; not yet paid (simulated).
- **paid**: Simulated payment recorded; waiting for both parties to confirm login.
- **active**: Both Buyer and Seller have confirmed login; rental is considered in progress.
- **completed**: Rental finished when the rental timer ends (Phase A: auto-complete at `ends_at`).
- **cancelled**: Buyer may cancel only while **pending** (unpaid). After **paid**, only Manager force-cancel in Admin for testing. Phase A changes status only — no refund engine.
_Avoid_: login_pushed, login_pushed_stuck, asset_verification, disputed, refunded (later phases unless we promote them); free-cancel windows and forfeit matrices (Phase B+)

**Rental duration**:
Seller-set length of the rental in whole **days** on the Listing (copied onto the Order when placed). Phase A does not auto-calculate duration from game currency.
_Avoid_: 哈夫币-based duration (later)

**ends_at**:
Timestamp when an Order should auto-complete. Phase A: set when the Order becomes **paid** as `paid_at + rental_days` (clock runs even if login confirm is late).
_Avoid_: Starting the clock only at active (rejected for Phase A)

**Rent**:
The rental fee amount (¥) charged to the Buyer for the Order. In Phase A the **Seller types** rent (and deposit) when creating the Listing; the platform does not auto-calculate rent from game stats.
_Avoid_: Price (alone — ambiguous with total), fee (ambiguous with platform fee), exchange-rate algorithm (out of Phase A)

**Deposit**:
An amount (¥) the Buyer is treated as putting down against misuse of the game account. In Phase A it is **displayed and included in the simulated pay total only** — no real hold, refund, forfeit, or manager disbursement.
_Avoid_: Bond, escrow (Phase B language when rails exist), security deposit as a separate product type

**Pay total (Phase A)**:
Rent + Deposit. The single amount the simulated payment treats as “paid.”
_Avoid_: Introducing handling fee or commission into Phase A totals

**Simulated payment**:
Recording that an Order is paid without calling WeChat/Alipay. No disbursement queue in Phase A.
_Avoid_: Payment (unqualified — in Phase B this means real gateway payment)

**Phase A happy path** (delivery scope, not a domain noun):
Seller creates Listing → Listing becomes orderable → Buyer places Order → system records simulated paid for rent+deposit → Buyer and Seller each confirm login → Order completes. No in-app QR, no real payment rails, no chat, no deposit refund/forfeit engine.

## Model conventions

Technical naming and structural conventions for Django models. Enforced by system checks in `common/checks.py` — `manage.py check` fails on violation.

### Naming

- **Lifecycle field**: `status` (TextChoices inner class `Status`). Never `state`, `phase`, or `stage`. _(enforced by `common.E001`)_
- **Temporal fields**: `_at` suffix (`paid_at`, `ends_at`, `succeeded_at`, `approved_at`, `executed_at`).
- **Activation flag**: `is_active`.
- **Timestamps**: inherit from `TimeStampedModel` (`common/models.py`). Never redefine `created_at`/`updated_at` on a model — inherit them.
- **Constraint names**: `app_model_descriptor` (e.g., `payments_payment_unique_provider_external_id`, `catalog_offering_unique_game_service`).

### Related fields

- **`on_delete=PROTECT`** as the default; `CASCADE` only for true ownership (child is meaningless without parent, e.g., `UserProfile.user`).
- **Always set `related_name`**; never rely on Django's default `_set`. _(enforced by `common.E010`)_
- **`related_name` patterns**: singular for 1:1 (`profile`), plural for 1:N (`listings`, `orders`, `payments`), `_as_role` for disambiguation (`orders_as_buyer`, `orders_as_seller`).
- Never use `related_name="+"` (disables reverse accessor) or `db_constraint=False` (drops DB-level FK constraint) without a documented reason.

## Operational playbooks

### Adding a new Game

One command creates the Game row + Offering rows (idempotent — safe to re-run):

```
python manage.py setup_game --slug "game_slug" --name "Game Name" --service-types account_rental
```

Then verify the catalog is complete:

```
python manage.py verify_catalog
```

The Game flows through the system via the FK chain `Game → Offering → Listing → Order → Payment`. No code changes needed outside the catalog app — the new Game is immediately available for sellers to create Listings against (as long as the service type is `account_rental`, the only Phase A-allowed type).

### Adding a new ServiceType

Adding a new service type (e.g., companion/陪玩, account trading) is a **pure data operation** — no code change or deploy required. The `is_active` flags on ServiceType/Offering/Game are the staging gate; sellers can create Listings against any active Offering regardless of service type.

> **Known Phase A limitation**: the Listing model's fields (`rent`, `deposit`, `rental_days`) are rental-shaped. Non-rental service types will use these fields with rental semantics until a future phase introduces per-service-type field schemas.

1. **Admin → Catalog → Service Types → Add** — create the ServiceType (name, code, `is_active=True`).
2. **Create Offerings** — for each game that supports the new service type:
   ```
   python manage.py setup_game --slug "existing_game" --name "..." --service-types new_code
   ```
3. **Verify**:
   ```
   python manage.py verify_catalog
   ```

