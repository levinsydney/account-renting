# Ubiquitous Language

Canonical domain language for the **game account rental marketplace**.  
Derived from `CONTEXT.md`, `GLOSSARY.md`, live models/services, admin/API surfaces, and recent architecture work (outbound disbursement, deadline policy, login QR).

This is the **language** file. It does **not** claim the codebase is full classic DDD (see **DDD implementation scorecard** at the end).

---

## People & roles

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **User** | A logged-in person on the platform; may act as Buyer and Seller on different Orders. | Customer, Account (identity sense) |
| **Buyer** | A User who places and pays for a rental Order on someone else’s Listing. | Renter, Tenant, Customer |
| **Seller** | A User who publishes a Listing for a game account they control and fulfills the rental. | Owner, Landlord |
| **Manager** | A staff User who operates the platform (approve listings, force-cancel, execute disbursements). | CS (distinct future role), “Admin” as a domain role |
| **CS** | Future dispute/login-mediation role; not modeled as a product role today. | Treating CS ≡ Manager |

## Catalog

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **Game** | A playable title the platform can offer services for (data row, not a per-game codebase). | Hard-coded single title in the client |
| **Service type** | A kind of marketplace service (e.g. `account_rental`). | Service (alone), battery |
| **Hall** | Seller/product name for a publish surface identified by a **Service type** code. | Calling the hall an **Offering** |
| **Offering** | Manager-only junction: one Game × one Service type (rates, availability, optional schema override). | Seller pick-list label; primary publish key for sellers |
| **Publish schema** | Field definitions that validate seller Listing **attributes** (Service type ⊕ Game ⊕ Offering override). | Client-only hard-coded forms with no server validation |

## Supply (Listings)

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **Listing** | A Seller-published rental offer under one Offering (hall + game resolved to Offering). | Product, Post, Ad |
| **Listing status** | Lifecycle of supply availability: `pending_review` → `active` → `rented` (also `rejected`, `archived`). | state / phase / stage |
| **Listing attributes** | Seller-supplied dynamic values on a Listing, validated against the publish schema. | Stuffing pay/commission math into attributes |
| **Listing reservation** | A 15m exclusive hold on a Listing when a Buyer places a pending Order; blocks other places while unexpired. | Soft lock without expiry; unlimited concurrent pendings on one Listing |

## Demand (Orders)

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **Order** | A Buyer’s rental of exactly one Listing through a lifecycle. | Booking, Trade, Transaction (as synonym for Order) |
| **Order status** | Lifecycle of the rental contract: `pending` → `paid` → `login_pushed` → `asset_verification` → `active_rental` → `completed` / `cancelled` / `refunded`. | `active` (old name), `login_pushed_stuck` as a persisted status |
| **Rent** | Rental fee amount (¥) snapshotted onto the Order at place time. | Price (alone), fee (alone) |
| **Deposit** | Security amount (¥) against misuse of the game account; part of pay total. | Bond, Escrow (as synonym for Deposit) |
| **Handling fee** | Platform fee amount charged to the Buyer on top of rent (rate configured on Offering, snapshotted). | Exposing rates as buyer UX |
| **Commission** | Platform share of rent retained from the Seller payout (rate on Offering, snapshotted). | Calling commission “fee” without qualifier |
| **Pay total** | Single charge amount: rent + handling fee amount + deposit. | Price, total without definition |
| **ends_at** | Timestamp when the Order should auto-complete (rental clock). | Starting the clock only at active_rental without explicit policy |
| **Force-cancel reason** | Fixed blame code when a Manager force-cancels (audit / fault). | Using reason as the disbursement type |
| **Login QR asset** | Order-scoped QR image uploaded by the Buyer after seller acknowledge. | Signed URL direct-to-storage as the product model |
| **Deadline policy** | Single place defining Order timer durations and overdue rules. | Copy-pasted timeout constants in tasks/views |

## Money

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **Payment** | Inbound payment attempt for an Order via a provider (fake / alipay / wechat); status `created` / `succeeded` / `failed`. | outbound disbursement, Transaction (as the entity name) |
| **Checkout** | Create Payment + gateway client payload only. | Treating checkout as full pay + inbound confirm |
| **Inbound payment** | Money-in: mark Payment succeeded and drive Order **paid**. | Settlement, payment capture, “settle payment” |
| **Disbursement** | Money-out intent for an Order (refund or payout), Manager-approved before execute. | Auto-payout without approval (current product rule) |
| **Outbound disbursement** | Money-out module: queue Disbursements, execute/reject, honesty of Order **refunded**. | Settlement, Payment (inbound), checkout |
| **Disbursement recipe** | Order-emitted force-cancel money intent: `full_refund_to_buyer` or `cancellation_payout_to_seller`. | Passing only force-cancel reason into outbound disbursement policy |
| **Refunded** | Terminal Order status meaning buyer-bound money-out has actually been executed. | “Refunded” while disbursements still pending |

## Disbursement types (money-out kinds)

| Term | Definition | Aliases to avoid |
| ---- | ---------- | ---------------- |
| **deposit_refund** | Return deposit to Buyer after completion. | Bond return |
| **seller_payout** | Pay Seller rent net of commission after completion. | Full rent to seller |
| **full_refund** | Return rent + handling + deposit to Buyer (typical non-buyer-fault force-cancel). | Partial ad-hoc refunds without type |
| **cancellation_payout_to_seller** | Pay Seller (rent net commission + deposit) on buyer-fault force-cancel. | Confusing with completion **seller_payout** |

---

## Relationships

- A **User** may be **Buyer** and/or **Seller** on different **Orders**; role is per Order, not a permanent User subtype.
- A **Manager** is a staff **User**; Manager is not the same long-term concept as **CS**.
- A **Game** and a **Service type** combine into zero or more **Offerings** (Manager matrix).
- Sellers publish via **Hall** (**Service type**) + **Game**; the system resolves the **Offering**.
- A **Listing** belongs to exactly one **Offering** and one **Seller**.
- An **Order** belongs to exactly one **Listing**, one **Buyer**, and one **Seller**.
- An **Order** may have many **Payments**; success of one drives **paid**.
- **Outbound disbursement** creates **Disbursements** for an **Order**; each **Disbursement** has one recipient **User**.
- On force-cancel, **Order** maps **Force-cancel reason** → **Disbursement recipe**; **Outbound disbursement** never re-interprets blame.
- **Listing reservation** is released on pay, buyer cancel of pending, or expiry sweep.
- **Listing** becomes **rented** when an Order is **paid**; returns toward **active** when the rental is released (complete / force-cancel).

---

## Example dialogue

> **Dev:** “When a **Manager** force-cancels an **Order** for `buyer_fault`, does **Outbound disbursement** look at the reason string?”  
> **Domain expert:** “No. The **Order** maps **Force-cancel reason** to a **Disbursement recipe** (`cancellation_payout_to_seller`). **Outbound disbursement** only queues the matching **Disbursement**.”  
> **Dev:** “And if the reason is `other`?”  
> **Domain expert:** “Reject it. Money paths must never be ambiguous — no recipe, no cancel.”  
> **Dev:** “After completion we still create **deposit_refund** and **seller_payout**. Is that a recipe too?”  
> **Domain expert:** “No. Completion is a separate **Outbound disbursement** path. Recipes are force-cancel only. **Refunded** only means buyer-bound disbursements were **executed**, not merely queued.”  
> **Dev:** “Seller-facing publish: do they pick an **Offering**?”  
> **Domain expert:** “They pick a **Hall** and a **Game**. **Offering** is Manager language; the API resolves it.”

---

## Flagged ambiguities

| Ambiguity | Recommendation |
| --------- | ---------------- |
| **Account** | Prefer **User** for platform identity; say **game account** when meaning the rented asset. Never use bare “account” in domain docs without qualifier. |
| **Admin** | Django Admin = tool. Domain role = **Manager**. Code may say `admin.py` / `is_staff`; product language should say Manager. |
| **Transaction** | Django `transaction.atomic` is infrastructure. Do **not** introduce a domain entity named Transaction for Order or Payment. |
| **Active** | **Listing** `active` ≠ **Order** `active_rental`. Always qualify. Order path is `… → active_rental → …` (never Order status `active`). |
| **Payment vs outbound disbursement** | Checkout creates Payment; **Inbound payment** = money-in. **Outbound disbursement** = money-out orchestration. **Disbursement** = the money-out record. Never “settle” for inbound pay. |
| **Reason vs recipe** | Force-cancel **reason** = blame/audit. **Disbursement recipe** = money intent. Do not collapse them. |
| **Hall vs Service type vs Offering** | Hall = product word for Service type code; Offering = Manager junction row. Sellers never “pick Offering” as primary UX. |
| **Dashboard** | Forbidden for buyer/seller “我的”. Personal/me language only. Manager monitor may later be dashboard; Admin is interim. |
| **Legacy docs** | `backend.md` / `backend-phase1.md` / `rough ideas.md` still use Customer, Escrow, Transaction entity, CS dashboard — treat as **historical**, not UL. Live truth: `CONTEXT.md` + this file + code. |

---

## Codebase alignment (term → where it lives)

| Term | Primary implementation |
| ---- | ---------------------- |
| Game / Service type / Offering / Publish schema | `apps/catalog` |
| Listing / Listing reservation / occupancy receivers | `apps/listings` |
| Order lifecycle / force-cancel / recipes / deadlines / login QR | `apps/orders` (+ `deadline_policy`, `disbursement_recipes`, `login_qr`) |
| Payment (in) / checkout / inbound payment / gateways | `apps/payments/services/checkout.py`, `inbound_payment.py`, gateways |
| outbound disbursement (out) / Disbursement execute | `apps/payments/services/outbound_disbursement.py` |
| Listing availability | `apps/listings/services/availability.py` |
| User / wallet balance / personal summary | `apps/users` |
| Status naming enforcement | `common/models.LifecycleModel`, `common/checks.py` |

---

## DDD implementation scorecard

**Verdict: partially DDD-aligned (pragmatic “Django DDD-lite”), not full classic DDD.**

| DDD practice | Status | Evidence |
| ------------ | ------ | -------- |
| **Ubiquitous language** | **Strong** | `CONTEXT.md`, `GLOSSARY.md`, model/API names, forbidden aliases in checks; roles Buyer/Seller/Manager used consistently in code |
| **Bounded contexts (logical)** | **Moderate** | App packages: catalog, listings, orders, payments, users map to contexts |
| **Bounded contexts (hard)** | **Weak** | Shared DB; cross-app model imports; outbound disbursement lives under `payments` package; occupancy side effects in listings receivers |
| **Aggregates / rich domain** | **Mixed** | **Order** is a real aggregate root (transitions on the model). **Listing** is thinner (status mostly set by receivers/services). **Payment** / **Disbursement** are mostly records + service functions |
| **Domain services** | **Present** | `place_order`, `create_listing`, `outbound_disbursement.*`, `deadline_policy`, `attach_login_qr`, checkout |
| **Domain events** | **Present (Django signals)** | `order_paid`, `order_completed`, `order_force_cancelled`, `disbursement_executed`, etc. |
| **Anti-corruption / ports** | **Partial** | Payment gateway interface + fake/alipay/wechat; admin/API as thin adapters in several places |
| **Repositories** | **Selector style** | `selectors.py` query modules, not formal repository interfaces |
| **Value objects** | **Weak** | Money as `Decimal` fields; enums as `TextChoices`; few immutable VO types |
| **Pure domain layer** | **No** | Domain behavior is on Django models/services (acceptable for this stack, not textbook layered DDD) |
| **Context map / ACL docs** | **Informal** | ADRs + CONTEXT seams; no formal context map diagram as living doc |
| **Enforced UL in code** | **Partial** | `common.E001` status naming; forbidden alias set in checks; not every forbidden synonym blocked at lint |

### What is implemented well

1. Shared language for **Order FSM**, **money-in vs money-out**, **reason vs recipe**.  
2. Lifecycle transitions and domain errors on Order.  
3. Outcome-oriented modules emerging: **Outbound disbursement**, **deadline policy**, **login QR**.  
4. Signals as integration seams between Orders ↔ Listings ↔ outbound disbursement.  
5. Explicit “aliases to avoid” in docs and some automated checks.

### What is *not* full DDD

1. **No pure domain model** independent of Django ORM.  
2. **Contexts are packages, not deployable boundaries** — fine for a modular monolith, not “full DDD strategic design.”  
3. **Anemic pockets** — Listing occupancy, catalog publish ownership still shallow relative to Order/outbound disbursement.  
4. **Doc drift** — Older PRD/`backend.md` docs may still say Order `active`, Customer, Escrow; live truth is GLOSSARY + CONTEXT + code.  
5. **Overloaded “account”** remains in product English (“game account rental”) by necessity; discipline required in code comments/UI.  
6. **No explicit aggregate invariants layer** beyond model methods + `select_for_update` services.

### Opinionated target for *this* repo

Do **not** chase textbook DDD folders (`domain/`, `application/`, `infrastructure/`) unless pain forces it.  
Prefer continuing **ubiquitous language + deep modules + thin adapters** (what you already did for Outbound disbursement / deadlines / QR):

- Keep **UL** as the source of truth (`GLOSSARY` short + `CONTEXT` full; this file for expanded tables/scorecard).  
- Treat each app as a **logical bounded context** with clear “must not own” rules.  
- Grow **rich behavior** where rules cluster (Order, outbound disbursement, occupancy next).  
- Keep Django models as the persistence model **and** primary domain carrier — that is intentional modular monolith DDD, not incomplete work.

**Bottom line:** the codebase **implements ubiquitous language and several tactical DDD patterns**, but it is **not fully implemented classic DDD** — and it does not need to be. It is a **language-first modular monolith** with improving aggregate depth.
