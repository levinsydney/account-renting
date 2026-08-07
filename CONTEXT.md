# Account Renting

Domain language, model conventions, and operational playbooks for the game-account rental marketplace.

**Live system truth** is the implemented backend (Order FSM through `active_rental` / `refunded`, Fake gateway pay path, Login QR, outbound disbursement, listing availability). Short must-use terms: [`GLOSSARY.md`](GLOSSARY.md). Product history lives in `docs/prd-phase-*.md` and `docs/adr/`. Not a tech-stack tutorial.

## Language

### Delivery phases

Phases label **delivery history**, not separate codebases. Prefer describing **current behavior** over “in Phase A we…”.

**Learning MVP (Phase A)** — *historical*:
First shippable rental shape with simulated pay and a thin end-to-end flow. No real payment rails required at the time.
_Avoid_: Phase 1 (overloaded with prior docs); treating Phase A scope as still binding on the live API

**Private beta rails (Phase B)** — *delivered shape*:
Money-first rails: gateway abstraction, Payment records, webhooks, refunds/disbursements with **stub/Fake adapters** until WeChat/Alipay production keys exist. After a successful charge, **money-out needs Manager approval**.
_Avoid_: Calling this “MVP”; shipping chat/CS/WebSocket as beta scope

**Core rental lifecycle (Phase C)** — *live*:
Order FSM (`pending` → … → `active_rental` → `completed` / `cancelled` / `refunded`), Login QR, dual confirm, asset verification, force-cancel reasons → disbursement recipes, deadline policy, listing reservation/availability, hybrid timers (ADR 0010).

**Catalog & publish (Phase D)** — *live*:
Offering matrix, hall + game resolve, composable publish schemas, listing `attributes`.

**Backend beta ops (Phase E)** — *live profile*:
`config.settings.beta`, operator runbooks, safety rails around open register / Fake webhook, etc. Product surface remains **API + Django Admin**.

### People

**User**:
A logged-in person on the platform. One User may act as Seller and as Buyer on different orders. Guest is not a separate product role (browse rules TBD).
_Avoid_: Account (ambiguous with game account), Customer

**Seller**:
A User who publishes a Listing for a game account they control and who acknowledges a rental Order.
_Avoid_: Owner, landlord

**Buyer**:
A User who places and pays for a rental Order on someone else’s Listing.
_Avoid_: Renter, tenant (unless we later need legal language)

**Manager**:
A staff User who operates the platform via **Django Admin**: approve/reject listings, force-cancel Orders (with reason), start rental when needed, approve/execute/reject Disbursements. Not a separate CS role.
_Avoid_: Admin (overload with Django Admin the tool), CS, customer service

**CS** (not built):
A future role that mediates login and disputes between Buyer and Seller. Not a product role today.
_Avoid_: Treating Manager and CS as the same long-term (they may split later)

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

**Personal API**:
Read-oriented REST for the **logged-in User’s own** home (“我的”): counts of their listings/orders, wallet balance, etc. Path language uses **personal** / **me**, not “dashboard.”
_Avoid_: Calling the user home panel a “dashboard”

**Dashboard API**:
**Manager-only** read APIs (or Admin views) for **system monitoring** — e.g. pending listings, open orders counts. Not for ordinary Users. No dedicated `apps/dashboard` package today; Admin is the interim surface.
_Avoid_: Putting buyer/seller “我的” under `/dashboard/`; real-time WebSocket (poll/refresh only)

**Listing**:
A Seller-published offer under one **Game–service offering** (internal), created via hall + Game, with rental money fields plus optional **attributes** for game/hall-specific facts.
_Avoid_: Product, post, ad

**Publish schema**:
Manager-configured field definitions used to validate seller `attributes` on create. Merge precedence: **Offering override > Game > ServiceType**.
_Avoid_: Client-only hard-coded forms per game with no server validation

**Listing status** (supply availability):
- **pending_review**: Seller has submitted; not orderable until a Manager approves.
- **active**: Manager-approved; Buyers may place an Order (subject to reservation).
- **rented**: Listing is taken after a successful **pay** (availability `on_paid`). Corresponds to a post-payment Order on that Listing (through the rental), not Order status name `active`.
- **rejected** / **archived**: Manager rejects, or Seller/Manager takes it off market.

**Exclusive hold + first pay wins**: While a **ListingReservation** is unexpired, another Buyer **cannot place** on that Listing. On pay, availability marks the Listing `rented`, releases the winner’s hold, and **supersedes** any other pending Orders on that Listing (real cancel transition, not bulk status update).
_Avoid_: Assuming unlimited concurrent pendings on one Listing; bulk-updating sibling Orders without a cancel transition; using Order status `active` (use `active_rental`)

**Order**:
A Buyer’s rental of one Listing through a lifecycle. One Order refers to one Listing.
_Avoid_: Booking, trade, transaction (transaction reserved for money movement later; Django `transaction.atomic` is infrastructure)

**Order status** (live FSM):
- **pending**: Order placed; not yet paid. Buyer may cancel. Exclusive **ListingReservation** applies.
- **paid**: Inbound payment succeeded; waiting for Seller to acknowledge.
- **login_pushed**: Seller has acknowledged; Buyer can upload login QR; both parties confirm login.
- **asset_verification**: Both parties confirmed login; 10-minute window where Buyer can report mismatch (maps to force-cancel `seller_fault` → full refund recipe).
- **active_rental**: Rental is in progress (legacy name was Order `active` — **do not use**).
- **completed**: Rental finished when the rental timer ends (auto-complete at `ends_at` from **paid** or **active_rental** via check-on-read / management command).
- **cancelled**: Buyer may cancel only while **pending**. After **paid**, Manager force-cancel (with reason), asset-mismatch path, or system timer auto-cancel. Money path depends on force-cancel reason / recipe when money-out applies.
- **refunded**: Terminal state — all buyer-bound disbursements have been **executed**. “Refunded” means money is actually back.
_Avoid_: `login_pushed_stuck` as a persisted status (use computed `is_login_stuck`); disputed/resolved sub-FSM (deferred)

**Cancel source** (signal kwargs for pending system/buyer cancel — not a DB column):
- **buyer** — buyer cancelled pending
- **superseded** — another Order on the Listing paid first
- **hold_expired** — ListingReservation timed out

**Rental duration**:
Seller-set length of the rental in whole **days** on the Listing (copied onto the Order when placed). Not auto-calculated from game currency.
_Avoid_: 哈夫币-based duration (later)

**ends_at**:
Timestamp when an Order should auto-complete. Set when the Order becomes **paid** as `paid_at + rental_days` (clock runs even if login confirm is late). Policy helper: `deadline_policy.compute_ends_at`.
_Avoid_: Starting the clock only at `active_rental`

**Rent**:
The rental fee amount (¥) charged to the Buyer for the Order. The **Seller types** rent (and deposit) when creating the Listing; the platform does not auto-calculate rent from game stats. Snapshotted onto the Order at place.
_Avoid_: Price (alone — ambiguous with total), fee (ambiguous with platform fee), exchange-rate algorithm as current product

**Deposit**:
An amount (¥) the Buyer is treated as putting down against misuse of the game account. On create, must be within **[1×, 5×] of rent** (`apps.listings.services.create`). Included in the pay total; returned via `deposit_refund` disbursement on completion, or included in `full_refund` / cancellation payout paths on force-cancel recipes.
_Avoid_: Bond, Escrow as synonyms for Deposit; security deposit as a separate product type

**Pay total**:
Rent + Handling fee amount + Deposit. The single amount the payment gateway charges. Handling fee and commission **rates** are invisible to buyers and sellers — only amounts where relevant are visible.
_Avoid_: Exposing commission_rate or handling_fee_rate in API responses

**Commission**:
A percentage of rent retained by the platform, configured per Offering. Snapshotted onto the Order at placement time. Deducted from the Seller's payout: `seller_payout = rent × (1 − commission_rate)`. Invisible to users.

**Handling fee**:
A percentage of rent charged to the Buyer on top of rent, configured per Offering. Snapshotted onto the Order at placement time. Added to pay total: `pay_total = rent + handling_fee_amount + deposit`. Invisible to users (only the amount is visible).

**Force-cancel reason**:
A fixed enum of 6 blame codes when a Manager force-cancels an order (audit / who is at fault). Distinct from the money path:
- **buyer_fault**: maps to disbursement recipe **cancellation_payout_to_seller**.
- **seller_fault** / **mutual_agree** / **platform_error** / **safety_fraud**: map to **full_refund_to_buyer**.
- **other**: Rejected — money paths must never be ambiguous.
_Avoid_: Treating reason as the disbursement type itself

**Disbursement recipe**:
Order-emitted money-out intent for force-cancel: **full_refund_to_buyer** or **cancellation_payout_to_seller**. Order maps force-cancel reason → recipe; Outbound disbursement queues Disbursements from the recipe only (never re-interprets blame). Completion is a separate outbound disbursement path (`deposit_refund` + `seller_payout`), not a recipe.
_Avoid_: Passing only ForceCancelReason into money-out policy

**Outbound disbursement**:
Money-out for a rental Order after completion or force-cancel: queue Disbursements pending Manager approval, execute/reject them, and mark the Order **refunded** when all buyer-bound disbursements are executed. Does not own checkout, **Inbound payment**, or mark-as-paid. Implementation: `apps.payments.services.outbound_disbursement`.
_Avoid_: Payment (inbound charge), gateway create_payment; calling money-out “settle” or “Settlement”

**Payment**:
Inbound charge **attempt** for an Order (provider, amount, status). Status: `created` → `succeeded` | `failed`. Not outbound disbursement.

**Checkout**:
Create Payment + gateway client payload only. Does not mark Order paid.

**Inbound payment**:
Money-in path after a charge is created: mark the **Payment** succeeded (idempotent), ensure the **Order** becomes **paid** (including **Listing availability** `assert_free_for_pay`), in one transaction. Does not mark the Listing `rented` (that is availability `on_paid` after `order_paid`). Not **Outbound disbursement**. Implementation: `apps.payments.services.inbound_payment`.
_Avoid_: settle / Settlement / payment capture for this path; “checkout” meaning the whole pay story; inbound payment owning listing take

**LoginQrAsset**:
An order-scoped QR code image uploaded by the Buyer after the Seller acknowledges. Backend-mediated upload (no signed URLs). Only one active QR per order; uploading a new one deactivates the old.

**ListingReservation**:
A 15-minute **exclusive** hold on a Listing created when a Buyer places an order. Another Buyer cannot place while the reservation is unexpired. Released on pay or when the pending Order is cancelled (buyer, superseded, or hold expired). Duration is part of **Deadline policy**; create/release/expire rules live under **Listing availability**.
_Avoid_: Treating reservation as Order-owned policy; scattering hold SQL across place, pay, and timers

**Listing availability**:
Whether a Listing is free to order, held under a **ListingReservation**, or taken (`rented`) by a paid rental — and the rules that claim a hold, assert free at pay, mark rented, supersede sibling pendings, expire holds, and return the Listing to `active` after complete or force-cancel. Does **not** include Buyer concurrency caps (max active/pending Orders per Buyer — those live in order placement). Implementation: `apps.listings.services.availability`.
_Avoid_: Occupancy (rejected name); stuffing caps or money into availability; bulk-updating sibling Orders without a real cancel transition

**Superseded pending**:
A pending Order cancelled by the platform because another Order on the same Listing was paid (first pay wins). Not buyer cancel and not force-cancel (no money-out). Order transition: system-only cancel with cancel source **superseded**.

**Hold expired**:
A pending Order cancelled by the platform because its **ListingReservation** timed out. Not buyer cancel and not superseded. Order transition: system-only cancel with cancel source **hold_expired**.

**Refunded**:
Terminal Order status. Entered after all buyer-bound disbursements (`deposit_refund`, `full_refund`) are **executed**. Seller-bound disbursements do not block this transition. The status is honest — "refunded" means money is actually back.

**Deadline policy**:
The single place that defines Order timer durations and who is overdue: seller-ack (30m from paid_at), login confirm (1h → `login_deadline_at`), auto-confirm silent party (15m), asset verification (10m), listing reservation hold (15m), and rental end (`ends_at`). Celery and check-on-read are adapters only (see ADR 0010 hybrid strategy). Implementation: `apps.orders.deadline_policy`.
_Avoid_: Duplicating timeout numbers in tasks or views

**Fake / simulated pay** (dev & private beta):
Default `PAYMENT_GATEWAY=fake`. Preferred path: checkout create Payment → Fake webhook → **inbound payment**. `simulate_pay` is a thin one-shot adapter (create + confirm). Successful rentals still queue **Disbursements** on complete / force-cancel for Manager approval — money-out is not skipped just because the gateway is Fake.
_Avoid_: Calling Fake pay “no outbound disbursement”; using “settle” / “Settlement” / “payment capture” for live language; treating live WeChat/Alipay as configured when they are not

**Happy path** (current product flow, not a domain noun):
Seller creates Listing → Manager approves → Buyer places Order (reservation) → checkout + Fake inbound payment → Seller acknowledges → Buyer uploads Login QR → both confirm login → asset verification → active_rental → complete at `ends_at` → Outbound disbursement queues deposit_refund + seller_payout → Manager executes → buyer-bound executed ⇒ Order **refunded** when applicable. No chat/CS/WebSocket/product SPA.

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

The Game flows through the system via the FK chain `Game → Offering → Listing → Order → Payment`. No code changes needed outside the catalog app for a new **account_rental**-shaped game — sellers can create Listings once an active Offering exists.

There is **no hard code guard** that only `account_rental` may be listed. Hall code defaults to `account_rental` on create when omitted.

### Adding a new ServiceType

Adding a new service type (e.g., companion/陪玩, account trading) is primarily a **data operation** — Admin + Offerings; no deploy required for the matrix itself. The `is_active` flags on ServiceType/Offering/Game are the staging gate; sellers can create Listings against any active Offering.

> **Known limitation**: Listing core fields (`rent`, `deposit`, `rental_days`) are **rental-shaped**. Non-rental service types still use these fields with rental semantics until a future design introduces per-service-type field schemas. Publish `attributes` + schemas cover extra facts, not a second money model.

1. **Admin → Catalog → Service Types → Add** — create the ServiceType (name, code, `is_active=True`).
2. **Create Offerings** — for each game that supports the new service type:
   ```
   python manage.py setup_game --slug "existing_game" --name "..." --service-types new_code
   ```
3. **Verify**:
   ```
   python manage.py verify_catalog
   ```

