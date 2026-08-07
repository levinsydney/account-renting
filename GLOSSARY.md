# Ubiquitous Language & Domain Glossary

Concise **ubiquitous language** for the game account rental marketplace.

All model names, field names, service interfaces, API serializers, and tests MUST use these terms.

Longer definitions, operational playbooks, and model conventions: [CONTEXT.md](CONTEXT.md).  
Expanded tables + DDD scorecard: [UBIQUITOUS_LANGUAGE.md](UBIQUITOUS_LANGUAGE.md).

---

## 1. Bounded Contexts

```
+-----------------------------------------------------------------------------------+
| Catalog                                                                           |
| - Game, ServiceType (Hall code), Offering (Game × ServiceType)                    |
| - Publish schema (ServiceType ⊕ Game ⊕ Offering override)                         |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Listings                                                                          |
| - Listing (Seller offer under one Offering)                                       |
| - Status: pending_review → active → rented (also rejected, archived)              |
| - ListingReservation (short exclusive hold on place)                              |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Orders                                                                            |
| - Order (Buyer rental of one Listing)                                             |
| - Status: pending → paid → login_pushed → asset_verification → active_rental      |
|           → completed | cancelled | refunded                                      |
| - Snapshots: rent, deposit, rental_days, fees/rates, paid_at, ends_at             |
| - Force-cancel reason → Disbursement recipe (Order owns the map)                    |
| - Deadline policy, Login QR asset                                                 |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Payments & outbound disbursement                                                             |
| - Payment (inbound attempt: created → succeeded | failed; fake / alipay / wechat) |
| - Checkout (create Payment) → Inbound payment (money-in → Order paid)             |
| - Outbound disbursement (money-out only: queue / execute / reject / mark refunded)           |
| - Disbursement (money-out intent record)                                          |
| - Disbursement status: pending_approval → approved → executed | rejected | failed |
+-----------------------------------------------------------------------------------+
```

Cross-cutting: **Users** (identity, wallet balance, personal summary). Roles Buyer/Seller are per Order, not User subtypes.

---

## 2. Roles

| Term | Definition | Forbidden aliases |
| :--- | :--- | :--- |
| **User** | Logged-in person; may be Buyer and Seller on different Orders. | Customer; Account (identity sense) |
| **Buyer** | User who places and pays for a rental Order. | Renter, Tenant |
| **Seller** | User who publishes a Listing and fulfills the rental. | Owner, Landlord |
| **Manager** | Staff User (Django Admin): approve listings, force-cancel, start rental, execute/reject disbursements. | CS (future distinct role); Admin (the tool, not the role) |
| **CS** | Future dispute/login-mediation role; not a product role today. | Treating CS ≡ Manager |

**Account:** say **User** for platform identity; say **game account** for the rented asset. Never bare “account” in domain docs without a qualifier.

---

## 3. Catalog

| Term | Definition |
| :--- | :--- |
| **Game** | Playable title as a catalog row (not a per-game codebase). |
| **Service type** | Kind of marketplace service (e.g. `account_rental`). |
| **Hall** | Seller/product name for a publish surface = Service type code. |
| **Offering** | Manager-only junction: Game × Service type (rates, availability, optional schema override). Not a seller pick-list label. |
| **Publish schema** | Field defs merged ServiceType ⊕ Game ⊕ Offering override; validates Listing attributes on create. |

Sellers publish with **Hall + Game**; the API resolves the **Offering**.

---

## 4. Listings

| Term | Definition |
| :--- | :--- |
| **Listing** | Seller offer under one Offering: common fields (title, rent, deposit, rental_days) + optional **attributes**. |
| **Listing status** | `pending_review` → `active` → `rented` (also `rejected`, `archived`). |
| **Listing attributes** | Seller dynamic bag validated against publish schema. |
| **Listing reservation** | 15m **exclusive** hold on place; another Buyer cannot place while unexpired. Released on pay, cancel, or expiry. |
| **Listing availability** | Claim/expire hold, assert free for pay, mark `rented`, supersede siblings, return to `active` on release. |

**Listing `active` ≠ Order `active_rental`.** Always qualify.

---

## 5. Orders

| Term | Definition |
| :--- | :--- |
| **Order** | Buyer’s rental of exactly one Listing through a lifecycle. |
| **Order status** | See path below. |
| **Rent** | Rental fee (¥), snapshotted at place. |
| **Deposit** | Security amount (¥) against misuse of the game account; part of pay total. |
| **Handling fee** | Platform fee amount to Buyer on top of rent (rate from Offering, snapshotted). |
| **Commission** | Platform share of rent retained from Seller payout (rate from Offering, snapshotted). |
| **Pay total** | `rent + handling_fee_amount + deposit` — single gateway charge. |
| **ends_at** | When the Order should auto-complete (rental clock; set at paid). |
| **Force-cancel reason** | Fixed blame enum on Manager force-cancel (audit). Not a disbursement type. |
| **Disbursement recipe** | Order-emitted force-cancel money intent only (see §6). |
| **Login QR asset** | Order-scoped QR image uploaded by Buyer after seller acknowledge. |
| **Deadline policy** | Single place for Order timer durations and overdue rules (`deadline_policy`). |
| **Cancel source** | Why a **pending** Order cancelled (signal kwargs): `buyer` \| `superseded` \| `hold_expired`. Not a DB column. |

### Order status (live)

| Status | Meaning |
| :--- | :--- |
| `pending` | Placed; not paid. Buyer may cancel. Exclusive listing reservation. |
| `paid` | Inbound payment succeeded; waiting for Seller acknowledge. |
| `login_pushed` | Seller acknowledged; Buyer uploads QR; both confirm login. |
| `asset_verification` | Both confirmed login; short window for mismatch report. |
| `active_rental` | Rental in progress (legacy name was Order `active` — do not use). |
| `completed` | Rental finished (auto-complete at `ends_at` from `paid` or `active_rental`). |
| `cancelled` | Cancelled (buyer pending-cancel, supersede, hold expired, Manager force-cancel, timers, asset mismatch). |
| `refunded` | Terminal; buyer-bound disbursements **executed** (money actually back). |

Computed (not persisted): **login stuck** (`is_login_stuck`) = `login_pushed` past `login_deadline_at`.

### Force-cancel reason → Disbursement recipe

| Force-cancel reason | Disbursement recipe |
| :--- | :--- |
| `buyer_fault` | `cancellation_payout_to_seller` |
| `seller_fault`, `mutual_agree`, `platform_error`, `safety_fraud` | `full_refund_to_buyer` |
| `other` | **Rejected** — money path must never be ambiguous |

Order owns the map. Outbound disbursement never re-interprets blame codes.

---

## 6. Money

| Term | Definition |
| :--- | :--- |
| **Payment** | Inbound payment attempt for an Order (provider + amount + status: `created` / `succeeded` / `failed`). |
| **Checkout** | Create Payment + gateway client payload only. |
| **Inbound payment** | Money-in: mark Payment succeeded and drive Order `paid` (with listing free-for-pay assert). Not outbound disbursement. |
| **Outbound disbursement** | Money-out module: queue Disbursements, Manager execute/reject, honesty of Order `refunded`. Does not own checkout or mark-as-paid. |
| **Disbursement** | Money-out intent record; Manager approves before execute. |
| **Disbursement recipe** | Force-cancel money intent only: `full_refund_to_buyer` \| `cancellation_payout_to_seller`. Completion is a separate outbound disbursement path (not a recipe). |

Preferred Fake path: create Payment → Fake webhook → **inbound payment**. Do not call inbound pay “settle” or “capture” as the module name.

### Disbursement types

| Type | When | Recipient |
| :--- | :--- | :--- |
| `deposit_refund` | Completion | Buyer (deposit) |
| `seller_payout` | Completion | Seller (rent × (1 − commission_rate)) |
| `full_refund` | Force-cancel recipe full refund | Buyer (**rent + handling fee + deposit**) |
| `cancellation_payout_to_seller` | Force-cancel recipe buyer fault | Seller (rent net commission + deposit) |

### Disbursement status

`pending_approval` → `approved` → `executed` (also `rejected`, `failed`).

**Refunded honesty:** Order becomes `refunded` only after buyer-bound disbursements (`deposit_refund`, `full_refund`) are **executed**. Seller-bound payouts do not block `refunded`.

---

## 7. Forbidden Terminology Matrix

| Forbidden alias | Use instead | Reason |
| :--- | :--- | :--- |
| `Customer` | `User` (or Buyer/Seller role) | Users play both roles |
| `Account` (identity) | `User` | Collides with game account |
| `Ad`, `Post`, `Product` | `Listing` | Market availability offer |
| `Booking`, `Trade`, `Transaction` (as Order) | `Order` | Rental contract lifecycle |
| `State`, `Phase`, `Stage` | `Status` | Enforced by `common.E001` |
| `Bond`, `Escrow` (as Deposit) | `Deposit` | Current product language |
| `active` (as Order status) | `active_rental` | Phase C rename |
| `login_pushed_stuck` (persisted) | computed `is_login_stuck` | Not a status row |
| Seller “pick an Offering” | Hall + Game | Offering is Manager matrix language |
| Buyer/Seller “dashboard” | personal / me | Dashboard reserved for Manager monitor language |
| Reason as money type | Force-cancel reason + Disbursement recipe | Blame ≠ money path |
| Payment for money-out | Outbound disbursement / Disbursement | Inbound vs outbound |
| “Settle” / Settlement / payment capture | Inbound payment or outbound disbursement (by direction) | ADR 0014/0018 + 0019 |
| Occupancy (module name) | Listing availability | ADR 0016 |

Django `transaction.atomic` is infrastructure, not a domain entity named Transaction.

---

## 8. Reference

| Doc | Role |
| :--- | :--- |
| [CONTEXT.md](CONTEXT.md) | Full domain language, conventions, playbooks |
| [UBIQUITOUS_LANGUAGE.md](UBIQUITOUS_LANGUAGE.md) | Expanded UL tables, relationships, DDD scorecard |
| [docs/adr/](docs/adr/) | Architecture decisions (timers, outbound disbursement, publish schema, …) |
| `common/checks.py` | Automated naming / related-name / alias guardrails |
