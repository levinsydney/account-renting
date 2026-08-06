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

**Hall** (seller/product language):
A publish surface identified by a **Service type** code (e.g. account rental hall = `account_rental`). Sellers pick a hall, then a Game; they do not pick an Offering.
_Avoid_: Calling the hall an Offering

**Game–service offering** (junction, **Manager-only** language):
Which service types are available for which games (many-to-many). Example: 三角洲行动 × account rental. Internally a Listing always FK’s to one **Offering** (rates + matrix). Manager **CRUD in Django Admin** (enable/disable pairs, rates, schema override). Sellers never select `offering_id` as the primary publish key — the system resolves Offering from `(service_type, game_id)`.
_Avoid_: Exposing Offering as seller UX; assuming every new service type gets Order FSM with zero code

**Offering resolve**:
Mapping seller **hall** (`service_type` code) + **Game** to an active **Offering** (or rejecting if missing/inactive). Catalog owns this rule; Listing create and publish-schema reads consume it — they do not redefine the matrix.
_Avoid_: Resolving Offering inside Listing-only modules as the source of truth; catalog depending on Listing create to resolve

**Offering configuration**:
Offering: `is_active`, notes, commission/handling rates, optional `listing_schema_override`. Game and ServiceType each have catalog `attributes` JSON (metadata) and **`listing_schema`** (list of publish field defs). Effective publish schema = ServiceType ⊕ Game ⊕ Offering override (later layers win by field `key`).
_Avoid_: Putting all config only in settings.py; visual form-builder product in early phases

**Listing fields**:
**Common rental core**: title, description, rent, deposit, rental_days, seller, offering FK. **Dynamic bag**: `attributes` JSON validated against the effective publish schema for the listing’s Offering. Empty schema → no extra attributes required.
_Avoid_: Putting pay/commission math in attributes; hard-coded per-game packages

**Personal API (Phase A)**:
Read-oriented REST for the **logged-in User’s own** home (“我的”): counts of their listings/orders, etc. Path language uses **personal** / **me**, not “dashboard.”
_Avoid_: Calling the user home panel a “dashboard”

**Dashboard API (Phase A)**:
**Manager-only** read APIs (or Admin views) for **system monitoring** — e.g. pending listings, open orders counts. Not for ordinary Users.
_Avoid_: Putting buyer/seller “我的” under `/dashboard/`; real-time WebSocket (poll/refresh only)

**Listing**:
A Seller-published offer under one **Game–service offering** (internal), created via hall + Game, with rental money fields plus optional **attributes** for game/hall-specific facts.
_Avoid_: Product, post, ad

**Publish schema**:
Manager-configured field definitions used to validate seller `attributes` on create. Merge precedence: **Offering override > Game > ServiceType**.
_Avoid_: Client-only hard-coded forms per game with no server validation

**Listing status (Phase A)**:
- **pending_review**: Seller has submitted; not orderable until a Manager approves.
- **active**: Manager-approved; Buyers may place an Order.
- **rented**: At least one Order on this Listing is **paid** or **active** (account is taken). Phase A: multiple **pending** Orders allowed; **first simulated pay wins**; other pendings on that Listing are **auto-cancelled**.
- **rejected** / **archived** (optional thin): Manager rejects, or Seller/Manager takes it off market.
_Avoid_: Full prior-PRD status soup in Phase A unless we explicitly add statuses later

**Order**:
A Buyer’s rental of one Listing through a lifecycle. One Order refers to one Listing.
_Avoid_: Booking, trade, transaction (transaction reserved for money movement later)

**Order status (Phase C)**:
- **pending**: Order placed; not yet paid.
- **paid**: Payment recorded; waiting for Seller to acknowledge.
- **login_pushed**: Seller has acknowledged; Buyer can upload login QR and both parties confirm login.
- **asset_verification**: Both parties confirmed login; 10-minute window where Buyer can report mismatch.
- **active_rental**: Rental is in progress (renamed from Phase A `active`).
- **completed**: Rental finished when the rental timer ends (auto-complete at `ends_at`).
- **cancelled**: Buyer may cancel only while **pending**. After **paid**, only Manager force-cancel (with reason) or system timer auto-cancel. Money path depends on force-cancel reason.
- **refunded**: Terminal state — all buyer-bound disbursements have been executed. "Refunded" means money is actually back.
_Avoid_: `login_pushed_stuck` as a persisted status (computed property instead); disputed/resolved sub-FSM (deferred)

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
An amount (¥) the Buyer is treated as putting down against misuse of the game account. Must be within [1×, 5×] of rent (Phase C). Included in the pay total; returned via deposit_refund disbursement on completion, or included in full_refund on force-cancel.
_Avoid_: Bond, escrow (Phase B language when rails exist), security deposit as a separate product type

**Pay total (Phase C)**:
Rent + Handling fee amount + Deposit. The single amount the payment gateway charges. Handling fee and commission rates are invisible to buyers and sellers — only amounts where relevant are visible.
_Avoid_: Exposing commission_rate or handling_fee_rate in API responses

**Commission** (Phase C):
A percentage of rent retained by the platform, configured per Offering. Snapshotted onto the Order at placement time. Deducted from the Seller's payout: `seller_payout = rent × (1 − commission_rate)`. Invisible to users.

**Handling fee** (Phase C):
A percentage of rent charged to the Buyer on top of rent, configured per Offering. Snapshotted onto the Order at placement time. Added to pay total: `pay_total = rent + handling_fee_amount + deposit`. Invisible to users (only the amount is visible).

**Force-cancel reason** (Phase C):
A fixed enum of 6 blame codes when a Manager force-cancels an order (audit / who is at fault). Distinct from the money path:
- **buyer_fault**: maps to settlement recipe **cancellation_payout_to_seller**.
- **seller_fault** / **mutual_agree** / **platform_error** / **safety_fraud**: map to **full_refund_to_buyer**.
- **other**: Rejected — money paths must never be ambiguous.
_Avoid_: Treating reason as the disbursement type itself

**Settlement recipe**:
Order-emitted money-out intent for force-cancel: **full_refund_to_buyer** or **cancellation_payout_to_seller**. Order maps force-cancel reason → recipe; Settlement queues Disbursements from the recipe only (never re-interprets blame). Completion is a separate Settlement path (deposit_refund + seller_payout), not a recipe.
_Avoid_: Passing only ForceCancelReason into money-out policy

**Settlement**:
Money-out for a rental Order after completion or force-cancel: queue Disbursements pending Manager approval, execute/reject them, and mark the Order **refunded** when all buyer-bound disbursements are executed. Does not own checkout, **Payment capture**, or mark-as-paid.
_Avoid_: Payment (inbound charge), gateway create_payment; calling money-out “settle” in the same breath as inbound capture

**Payment capture**:
Money-in path after a charge is created: mark the **Payment** succeeded (idempotent), ensure the **Order** becomes **paid** (including **Listing availability** assert that the Listing is still free for pay), in one transaction. Checkout only creates the Payment and gateway client payload; capture does not mark the Listing `rented` (that is availability `on_paid` after `order_paid`). Not **Settlement**.
_Avoid_: settle / Settlement for this path; “checkout” meaning the whole pay story; capture owning listing take

**LoginQrAsset** (Phase C):
An order-scoped QR code image uploaded by the Buyer after the Seller acknowledges. Backend-mediated upload (no signed URLs). Only one active QR per order; uploading a new one deactivates the old.

**ListingReservation** (Phase C):
A 15-minute **exclusive** hold on a Listing created when a Buyer places an order. Another Buyer cannot place while the reservation is unexpired. Released on pay or when the pending Order is cancelled (buyer, superseded, or hold expired). Duration is part of **Deadline policy**; create/release/expire rules live under **Listing availability**.
_Avoid_: Treating reservation as Order-owned policy; scattering hold SQL across place, pay, and timers

**Listing availability** (Phase C):
Whether a Listing is free to order, held under a **ListingReservation**, or taken (`rented`) by a paid rental — and the rules that claim a hold, assert free at pay, mark rented, supersede sibling pendings, expire holds, and return the Listing to `active` after complete or force-cancel. Does **not** include Buyer concurrency caps (max active/pending Orders per Buyer).
_Avoid_: Occupancy (rejected name); stuffing caps or money into availability; bulk-updating sibling Orders without a real cancel transition

**Superseded pending** (Phase C):
A pending Order cancelled by the platform because another Order on the same Listing was paid (first pay wins). Not buyer cancel and not force-cancel (no money-out). Order transition: system-only cancel with cancel source **superseded**.

**Hold expired** (Phase C):
A pending Order cancelled by the platform because its **ListingReservation** timed out. Not buyer cancel and not superseded. Order transition: system-only cancel with cancel source **hold_expired**.

**Refunded** (Phase C):
Terminal Order status. Entered from completed or cancelled after all buyer-bound disbursements (deposit_refund, full_refund) are executed. Seller-bound disbursements do not block this transition. The status is honest — "refunded" means money is actually back.

**Deadline policy** (Phase C):
The single place that defines Order timer durations and who is overdue: seller-ack (30m from paid_at), login confirm (1h → `login_deadline_at`), auto-confirm silent party (15m), asset verification (10m), listing reservation hold (15m), and rental end (`ends_at`). Celery and check-on-read are adapters only (see ADR 0010 hybrid strategy).
_Avoid_: Duplicating timeout numbers in tasks or views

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

