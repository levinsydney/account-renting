# Backend PRD — Game Account Rental Platform

| Field | Detail |
|---|---|
| Document Version | 3.4a (Inline Scatter & QR Cancel) |
| Date | 2026-06-29 |
| Status | **Lean — Under Review** |
| Split From | [PRD for entire project.md](./PRD%20for%20entire%20project.md) |
| Counterpart | [prd_frontend.md](./prd_frontend.md) |

---

## 1. Overview

### 1.1 Solution (Backend Scope)

A **Django backend** powering an H5 web application where:
- REST APIs serve listing, order, payment, and user management endpoints
- **Django Channels** provides real-time WebSocket connections for chatbox **(Phase 2 — §17)**; Phase 1 is REST + Celery only
- **WeChat Pay and Alipay** escrow protect both parties through a deposit system
- A **transparent commission model** is implemented server-side
- A **Django Admin** panel gives system managers control over commission rates, handling fees, user management, and dispute resolution
- **Celery** handles **all** async tasks (payment callbacks, timer expirations, notifications, dispatch) with robust, guaranteed fallback mechanisms
- **Redis** is used in production as a high-performance cache, channel layer, broker, and real-time status tracker (CS online heartbeat state + assignment queue)

### 1.2 Platform Scope

- **PC games only** (starting with 三角洲行动)
- **Django backend** — PostgreSQL (prod) / SQLite (dev), Redis (prod) / in-memory (dev), Celery, Alibaba OSS (prod) / local disk (dev). **Runtime:** Python 3.13, Django 6.0.x, Celery 5.6+
- **REST API + WebSocket** — consumed by **React H5 frontend (PC + mobile)**; WeChat mini-program cancelled (platform decision — H5 OAuth/Pay chosen over mini-program JSAPI). WebSocket is Phase 2 (§17); Phase 1 is REST only.

---

## 2. System Architecture & Technology Stack

### 2.1 Project & Code Layout (v3.4)

- **Framework:** the REST API layer is built on **Django REST Framework** with **django-filters** as the standard mechanism for all list-endpoint query filtering (e.g., §6.4 listing filters, §6.2.2 order params). HTTP-layer logic lives in each app's `api/` subpackage (`api/views.py`, `api/serializers.py`, `api/urls.py`, `api/validators.py`), separate from `services/`/`selectors/`.
- **Layered architecture (no business logic in views/serializers/models):** views are HTTP adapters (request/response only); serializers perform validation/translation only; models define data schema and constraints only; **business logic lives in `services/`** as named classes/methods; **read queries live in `selectors/`**. Each important business action (e.g., `create_order`, `acknowledge_order`, `confirm_login`, `report_asset_mismatch`, `approve_disbursement`, `seller_payout`, `withdraw`, `force_cancel`) is a dedicated, named service method or class — e.g., `OrderStateMachine` (§10.3 authority), `PricingService` (6-factor), `DisbursementService`. Reconciles FR-218/§3.2 (rules currently stated at the serializer layer — these move to services; serializers only translate/validation-report).
- **Per-app structure:** one `admin.py`, one `models.py`, one `api/urls.py` per app; each app's routes are included from `config/urls.py` under `/api/v1/`. Settings split by environment (`config/settings/{base,dev,prod,test}.py`); environment-varying values via env vars. Full tree + app responsibilities → §15.

### 2.4 External Service Integrations

| Service | Purpose | Protocol | Dev Placeholder |
|---|---|---|---|
| **WeChat OAuth H5** | Primary user authentication | HTTPS REST | Deterministic dev stub users |
| **WeChat Pay H5** | Buyer payment + deposit escrow + refunds | HTTPS REST + webhooks | Fake URLs + simulated webhook |
| **Alipay H5** | Buyer payment + deposit escrow + refunds | HTTPS REST + webhooks | Fake pre-auth + simulator |
| **SMS Provider** | Phone verification codes, critical payment alerts | HTTPS REST | Console + dev log panel |
| **WeChat Service Account** | Push notifications to users who follow official account | HTTPS REST (template messages) | Console + log |

#### 2.4.1 Gateway Escrow & Deposit Capability Matrix

To manage high-value user deposits without architectural friction, the platform handles WeChat Pay and Alipay differently at the API and settlement level:

| Feature / Gateway | Alipay H5 | WeChat Pay H5 |
|---|---|---|
| **Escrow Freeze API** | **Supported Native Pre-Authorization** (`alipay.fund.auth.order.freeze`). Buyer's funds are frozen and held in Alipay's secure network without a credit card charge. | **Not Supported** for generic mobile/H5 web applications. |
| **Production Implementation Design** | Uses native Alipay pre-authorization (freeze upon order creation, unfreeze/release upon completed rental). **Fallback (M-18):** on `fund.auth.order.freeze` failure, auto-re-issue via `trade.create` and set `Order.payment_method_fallback='alipay_charge_refund'`; user-facing notification "Using Alipay direct-charge for this order" is shown. | Uses the **Charge-and-Refund** model. The total payment (Rent + Fee + Deposit) is fully charged at checkout and held in the platform's merchant escrow account. |
| **Deposit Release Mechanism** | Automated API trigger of `alipay.fund.auth.order.unfreeze` upon admin approval (see §10). Action is instant, zero-cost, does not touch platform balances. | Automated API trigger of WeChat's `/v3/refund/domestic/refunds` API upon admin approval. |
| **Escrow Holding Location** | Alipay Network Escrow. | Platform's Merchant Payment Escrow. |
| **Refund Limitations** | None (funds are merely unfrozen). | Must occur within 180 days of original charge (safe for standard 3-day rental dispute window; **extensions re-charge past day 180 — see FR-515 / §10.1 refund-window cliff**). |
| **Approval Authority** | **Manual admin approval required (C-06, §10)** — Celery task creates `Disbursement` record, admin clicks to execute. | **Manual admin approval required** — same Disbursement queue. |

---

## 3. Objectives & Success Metrics

### 3.1 Phase 1 Objectives

| Objective | Description |
|---|---|
| O1 | Launch a functional rental platform for 三角洲行动 |
| O2 | Enable end-to-end rental flow: browse → order → seller acknowledge → login push → asset verification → play → complete |
| O3 | Implement secure deposit and payment via WeChat Pay + Alipay |
| O4 | Provide order-party communication via notifications (browser push / WeChat SA / SMS); real-time chatbox deferred to Phase 2 |
| O5 | Equip system manager with admin tools for commission, handling fees, users, dispute management, and disbursement approval |

---

## 4. Functional Requirements

### FR-100: Authentication & User Management

| ID | Requirement | Priority |
|---|---|---|
| FR-101 | System shall support **WeChat OAuth H5** as the primary authentication method (redirect flow) | P0 |
| FR-102 | System shall support **phone number + SMS verification code** as a fallback authentication method | P0 |
| FR-103 | System shall create a user record on first login (via either method) | P0 |
| FR-104 | System shall support multiple roles per user (buyer + seller on same account) | P0 |
| FR-105 | System shall issue JWT tokens for API authentication after login | P0 |
| FR-106 | System shall allow system manager to assign/revoke CS role in Django Admin | P0 |
| FR-107 | Guest users (not logged in) shall be able to browse listings but only see **rent + deposit** (handling fee hidden) | P0 |
| FR-108 | Alipay is used for **payment only** — no Alipay OAuth/login | P0 |
| FR-109 | JWT shall support **server-side revocation**: `POST /api/v1/auth/logout/` (single device); `POST /api/v1/auth/revoke-all/` (all devices); `User.password_changed_at` invalidates all sessions issued before it; admin can force-logout a user | P0 |
| FR-110 | WeChat OAuth `state` parameter shall be randomly generated per attempt, server-stored, single-use, and IP-bound; OAuth code single-use within 5 min | P0 |

> **RBAC (v3.4, consolidated — FR-107X, P0):** the system shall enforce a unified Role-Based Access Control layer — a defined role taxonomy (`user`, `CS` [P2], `Manager`) backed by DRF permission classes (`IsAuthenticated`, `IsOwner`, `IsCS`, `IsManager`, and per-resource ownership checks `IsSellerOfListing`/`IsBuyerOfOrder`/`IsParticipantInRoom`/`IsCSAssigned`) under `common/permissions/`. Every admin-adjacent endpoint (Django Admin ModelAdmin registrations and the §6.12/§6.13 Manager REST APIs) is gated by the minimum-necessary role; role assignment/revocation is itself a Manager-only action logged in `AdminAuditLog` (FR-511).

---

### FR-200: Game & Listing Management

| ID | Requirement | Priority |
|---|---|---|
| FR-201 | System shall support a `Game` entity with name, icon, configurable attribute schema, and rental calculation rules | P0 |
| FR-202 | System shall launch with 三角洲行动 as the only game | P0 |
| FR-203 | Sellers shall create listings by selecting a game, filling in attributes (JSONField validated against `GameServiceConfig.attribute_schema` using `jsonschema` Draft 2020-12), uploading verification screenshots, and **setting a deposit amount** | P0 |
| FR-204 | Each listing represents one game account; the same account cannot have overlapping active listings — enforced via partial unique index on `account_hash WHERE status IN ('active','rented','pending_review')`. **Rationale:** a game account is usable by one party at a time, so it carries at most one active listing regardless of service type. | P0 |
| FR-205 | Listings shall have statuses: `draft`, `pending_review`, `active`, `rented`, `suspended`, `archived` | P0 |
| FR-206 | System manager shall approve/reject listings in Django Admin before they go `active` | P0 |
| FR-207 | Seller can list multiple different accounts simultaneously | P0 |
| FR-218 | A user may not place an order on their own listing (`buyer != listing.seller`); the order serializer rejects with `business_rule_violation`. | P0 |
| FR-209 | Listing shall display seller-uploaded screenshots of the game account | P0 |
| FR-210 | For 三角洲行动, **rent** shall be auto-calculated using a **6-factor dynamic exchange rate algorithm** (see §3.1). Havoc coins input manually by seller in units of 万 (10,000). Final rent = `ceil((1 / ratio_denominator) × havoc_coins_wan)` | P0 |
| FR-211 | For 三角洲行动, **rental duration** shall be auto-calculated: `ceil(havoc_coins / daily_depreciation)` days. Daily depreciation default: 20M (2000万). Rental period is system-calculated and cannot be modified by the seller | P0 |
| FR-212 | Listing detail fields for 三角洲行动 — see §3.1 Publishing Validation below | P0 |
| FR-213 | Seller shall have lifecycle endpoints to suspend, reactivate, and unarchive listings (replacing ad-hoc status changes): `POST /api/v1/listings/{id}/suspend/`, `/reactivate/`, `/unarchive/` (M-26) | P0 |
| FR-214 | When admin edits `GameServiceConfig.attribute_schema` after listings exist, system shall run back-fill re-validation and surface a "preview impact" report before committing (M-13) | P1 |
| FR-215 | `GameServiceConfig` rows carry `version` integer; migrations on dynamic attributes are versioned | P0 |

#### 3.1 Publishing Billing Logic (Server-Side Calculations)

##### 3.1.1 RMB-to-Havoc Coins Exchange Rate Algorithm (6-Factor System)

The exchange rate between RMB and 哈夫币 is dynamically calculated based on **6 account quality factors**:

**Factor Definition:**

| # | Factor | Max/Required Value | Grading |
|---|---|---|---|
| 1 | Insurance (保险) | 3×3 (9 slots) | Graded by max level |
| 2 | Stamina Level (体力) | Level 7 | Graded by max level |
| 3 | Weight Level (负重) | Level 7 | Graded by max level |
| 4 | Knife Skin (刀皮) | Owns any | Graded by ownership: yes/no |
| 5 | Gun Skin (砖石枪皮) | Owns any Brick-tier skin | Graded by ownership: yes/no |
| 6 | Operator Red Skin (干员红皮) | Owns any | Graded by ownership: yes/no |

**Algorithm:**
$$\text{ratio\_denominator} = 35 + \text{unmet\_count} + \begin{cases} 2 & \text{if unmet\_count} > 4 \\ 0 & \text{otherwise} \end{cases}$$

| Factors Met | Unmet Count | Ratio Denominator | Exchange Rate |
|---|---|---|---|
| 6/6 | 0 | 35 | 1:35 |
| 5/6 | 1 | 36 | 1:36 |
| 4/6 | 2 | 37 | 1:37 |
| 3/6 | 3 | 38 | 1:38 |
| 2/6 | 4 | 39 | 1:39 |
| 1/6 | 5 | 40 + 2 = 42 | 1:42 |
| 0/6 | 6 | 40 + 2 = 42 (capped) | 1:42 |

> **Note:** When more than 4 factors are unmet, an additional penalty of +2 is applied to the denominator.
>
> **Attribute → factor mapping:** the 6 factors are read from `Listing.attributes` (validated by `GameServiceConfig.attribute_schema`): `insurance_level`→F1, `stamina_level`→F2, `weight_level`→F3, `has_knife_skin`→F4, `has_brick_gun_skin`→F5 (枪皮 with `rarity=brick`, FR-1215), `has_operator_red_skin`→F6.

**Examples:**
- *Example 1:* Meets 5/6 factors (Stamina not max). Ratio = 1:**36**.
- *Example 2:* Meets only 1 factor (5 unmet, >4). Ratio = 1:**42** (35 + 5 + 2).

##### 3.1.2 Rental Fee Calculation
$$\text{Rental Fee} = \left\lceil \frac{1}{\text{ratio\_denominator}} \times \text{Havoc Coins (万)} \right\rceil$$
- Havoc coin amount is **manually input by the seller** in units of 万 (10,000).
- Result is **rounded up** (ceiling) to the nearest integer (元).

##### 3.1.3 Settlement Amount Calculation
$$\text{Settlement} = \left\lceil \text{Rental Fee} \times (1 - \text{commission\_rate}) \times 10 \right\rceil \div 10$$
- Default commission rate: **5%** (configurable by admin).
- Result is **rounded up to 1 decimal place**.

##### 3.1.4 Rental Period Calculation
$$\text{Rental Period (days)} = \left\lceil \frac{\text{Havoc Coins (万)}}{\text{Daily Depreciation (万)}} \right\rceil$$
- Default daily depreciation: **2000万** (20M, configurable by admin).
- Result is **rounded up** to the nearest whole day.
- Rental period is **automatically calculated by the system** and cannot be modified by sellers.

##### 3.1.5 Admin Configurability
All of the above algorithms **must be fully configurable** by system managers through the Django Admin panel:
- Stored in `GameServiceConfig.pricing_config` JSONField.
- Stored in `CommissionConfig` (default 5%, per-game/service-type).
- Admin shall have full **CRUD** on all game-specific catalog data: `GameItem` and `Skin` catalog.

#### 3.2 Publishing Validation Rules (Server-Side Enforcement)

| Rule | Description | Backend Handling |
|---|---|---|
| Anti-Cheat Screenshot Enforcement | Posting blocked if 腾讯安全中心 or 纯币 screenshot files are missing | API returns 400 with field-specific error |
| Beacon Level Validation (≥ 38) | Accounts with `beacon_level` below 38 prohibited from listing. Range: integers 0–60 | Model-level validation + serializer check |
| KD Ratio Validation | Manual numeric input, range 0–100, supports 1 decimal place | Serializer validates `0.0 ≤ kd_ratio ≤ 100.0` |
| Time-Window Safety Check | `online_end` must succeed `online_start` | Model `clean()` method raises `ValidationError` |
| Password Acknowledgement | `change_password_acknowledged` must be `True` | Serializer rejects if False |
| Province/City Default & Fallback | Defaults to province/city derived from seller's current IP address via Geo-IP resolver. **If geo-IP resolution fails, is delayed, or worker blocks, system instantly falls back to the seller's last cached/known login province/city, or platform default city** | Instant fallback resolved in serializer `create()` to ensure no listing block |
| `attribute_schema` validation | `Listing.attributes` validated against `GameServiceConfig.attribute_schema` using `jsonschema` Draft 2020-12 (M-07) | Errors return `400` with `details[].path` and `details[].message` |
| Listing `account_hash` | SHA-256 of normalized account identifier (game + server + login_id) — derived on create | Partial unique index prevents overlapping active listings (FR-204, H-28) |

---

### FR-300: Pricing & Commission

| ID | Requirement | Priority |
|---|---|---|
| FR-301 | System shall use a **transparent commission model** — both buyers and sellers can see the commission ratio | P0 |
| FR-302 | Default platform commission: **5% of rent** (deducted from seller payout), adjustable by admin | P0 |
| FR-303 | Handling fee: **default 5% of rent**, charged to buyer only, adjustable by admin | P0 |
| FR-304 | Handling fee shall be **visible only to logged-in users** (hidden from guests) | P0 |
| FR-305 | Deposit: **set by seller** when creating listing, bounded to `[1× rent, 5× rent]` (multipliers configurable in `GameServiceConfig.deposit_bounds`; rent as an account-value proxy); system manager can override in Django Admin. Mandatory (FR-513) and never ¥0. | P0 |
| FR-306 | Buyer total payment = **Rent + Handling fee + Deposit** | P0 |
| FR-307 | **Cancellation refund matrix (single source of truth — §10.4 "Financial Verbs Glossary"):**<br>• Within 1 hr of `paid_at` (free-cancel window): full refund of **rent + handling fee + deposit** (`cancellation_fee = 0`)<br>• After 1 hr, on buyer cancel (pre- or during `active_rental`): **rent and deposit forfeited to seller** (handling fee retained by platform); `cancellation_fee = rent + deposit`<br>• During `asset_verification` with CS-confirmed mismatch: full refund of **rent + handling fee + deposit** | P0 |
| FR-308 | For 三角洲行动, rent is dynamically calculated per the 6-factor exchange rate algorithm — see FR-210 and §3.1.1–3.1.2 (formula and 万 unit) | P0 |
| FR-310 | All `Disbursement` records (deposit refund, seller payout, deposit deduction, cancellation payout) require manual admin approval (C-06, §10). The Disbursement Approval Queue (§10.2 Approval Authority Matrix; endpoints in §6.12) is the only path to execute payouts — there are no pre-approved automated disbursements | P0 |

---

### FR-400: Order Lifecycle



| ID | Requirement | Priority |
|---|---|---|
| FR-401 | For 三角洲行动, **rental duration is auto-calculated** from 哈夫币 (buyer does not choose duration) | P0 |
| FR-402 | System shall calculate total price (rent + handling fee + deposit) and present to buyer for confirmation | P0 |
| FR-403 | Order lifecycle state transitions — see §10.3 (Canonical Transitions) and the Order State Machine diagram for the authoritative single source of truth (happy path, disputed branch `active_rental → disputed → resolved → refunded`, and `login_pushed_stuck` branch) | P0 |
| FR-403A | **H5 Frontend tabs to DB Status Mapping**: To resolve lifecycle vocabulary, frontend tabs shall map to DB statuses as follows:<br>- **待付款 (Pending Payment)**: `pending`<br>- **交易中 (In Transaction)**: `paid`, `login_pushed`, `login_pushed_stuck`, `in_use`, `asset_verification`, `active_rental`<br>- **已完成 (Completed)**: `completed`<br>- **已取消 (Cancelled)**: `cancelled`<br>- **售后中 (Disputed/After-Sales)**: `disputed`, `resolved`<br>- **已退款 (Refunded)**: `refunded` | P0 |
| FR-405 | **Unified Timing Anchors** (the single source of truth — also referenced in §10):<br>- `created_at`: Order placement timestamp.<br>- `payment_timeout_at`: `created_at + 15 minutes`.<br>- `paid_at`: Gateway payment confirmation.<br>- `login_pushed_at`: When seller acknowledges (FR-405a).<br>- `login_deadline_at`: `paid_at + 1 hour` (1-hour login window anchor).<br>- `seller_ack_deadline_at`: `paid_at + 30 minutes` (NEW — seller must Acknowledge within 30 min of payment; see FR-405a).<br>- `login_confirmed_at`: Date both parties confirm login.<br>- `rental_started_at`: Set equal to `login_confirmed_at` (or `paid_at + 1 hour` if the 1-hour window expires and the order still progresses to active rental via a delayed confirmation).<br>- `expires_at`: **`login_confirmed_at + 10 minutes (asset verification) + rental_duration_days` — Option A (C-02).** Guarantees the full paid rental time plus a free 10-minute verification window that does not eat into paid play time. (If the 1-hour window expires and the order still progresses via delayed login, `expires_at` is similarly anchored to the actual `login_confirmed_at`.)<br>- `asset_verification_ends_at`: `login_confirmed_at + 10 minutes` (guaranteed).<br>- `grace_expires_at`: `expires_at + 10 minutes`.<br>- `dispute_window_ends_at`: **`expires_at + 3 calendar days`** (C-10) — 3 calendar days from the day after `expires_at` (i.e., 72h on average; resolves to 72h via `expires_at + timedelta(days=3)`). | P0 |
| FR-405a | **Seller Acknowledge flow (C-12):**<br>1. Order transitions `paid → login_pushed` **only** when the seller calls `POST /api/v1/orders/{id}/acknowledge/`.<br>2. If the seller does not acknowledge within `seller_ack_deadline_at` (`paid_at + 30 min`), the system fires a CS escalation alert through the WebSocket (fallback: default Admin + invite System Admin). If the seller has **still** not acknowledged by `login_deadline_at` (`paid_at + 1 hour`), the order auto-cancels `paid → cancelled` with a **full refund to the buyer** (seller no-show); the seller is flagged in `AdminAuditLog`.<br>3. Free-cancel window for the buyer (FR-406) starts at `paid_at` regardless of acknowledge.<br>4. If the seller acknowledged but the buyer does not log in within 1 hour, the order moves to `login_pushed_stuck` per FR-407 (buyer no-show). | P0 |
| FR-406 | **1-hour login window** (hard cap anchored to `paid_at`): buyer can cancel **for free** (full refund of rent + handling fee + deposit) during the first hour after payment (`paid_at + 1 hour`). This free-cancel right protects the buyer if the seller acknowledges late and leaves insufficient login time. | P0 |
| FR-407 | **After 1 hour with no login**: if the seller acknowledged (`paid → login_pushed`) but the buyer did not log in, the order transitions `login_pushed → login_pushed_stuck` (C-01, buyer no-show). If the seller **never** acknowledged, the order transitions `paid → cancelled` with a **full refund to the buyer** (seller no-show) — see FR-405a#2. In `login_pushed_stuck`:<br>1. Entering the state does **not** itself forfeit funds — the *free cancellation* window has expired, so if the buyer cancels (or the +24h hard terminal deadline fires), rent and deposit are forfeited to the seller (handling fee retained by platform).<br>2. The system fires a **CS Escalation Alert** through the chatbox WebSocket. **Fallback**: if no CS agents are online, default Admin is assigned and System Admin is invited.<br>3. A delayed login confirmation can still transition `login_pushed_stuck → in_use` (and `rental_started_at = login_confirmed_at`); `expires_at` is recomputed from the new `login_confirmed_at` per FR-405 — in which case **no forfeiture occurs**. | P0 |
| FR-408 | System must display warning at checkout: **"If not logged in within 1 hour, the order will continue and deposit and rent are strictly non-refundable"** | P0 |
| FR-409 | After login confirmation, a **10-minute asset verification window** opens (see FR-750/FR-751); the full 10 minutes are guaranteed per FR-752 (Option A, FR-405) | P0 |
| FR-410 | Asset verification **does NOT count against paid rental time** — the 10 min is added on top via Option A's `expires_at = login_confirmed_at + 10 min + duration` | P0 |
| FR-411 | Buyer can cancel **after asset verification** or **during active rental**, but **rent and deposit are forfeited to the seller** (handling fee retained by platform) | P0 |
| FR-412 | **Buyer activity cap (H-10, H-30):** Maximum 2 active orders (in `paid`, `login_pushed`, `login_pushed_stuck`, `in_use`, `asset_verification`, or `active_rental` states); maximum 1 `pending` (unpaid) order at any time. Multi-account bypass mitigation: `wechat_unionid` UNIQUE; sellers must bind phone; KYC threshold for cumulative withdraw >¥1000. (Enforcement mechanics — partial unique index on `buyer_id` WHERE `status='pending'` and an atomic counter with `SELECT FOR UPDATE` — are impl detail.) | P0 |
| FR-413 | **Double-Lock Strategy (renamed to "TTL Reservation + Atomic Lock" — H-32):**<br>1. Order creation (`pending` state) inserts a row into `ListingReservation(listing_id PK, expires_at=now+15min, order_id)`. If the row already exists and is unexpired, creation returns `409 Conflict`. Expired rows are cleaned by a Celery Beat sweep.<br>2. The payment callback acquires a Redis distributed lock (prod) or in-process lock (dev) keyed `lock:listing:{id}`; inside, it runs `SELECT ... FOR UPDATE` on the Listing row. If `status != 'active'`, the payment is voided and a 100% refund is triggered.<br>3. Wallet operations (deduct / credit) use atomic `UPDATE ... WHERE balance >= X` to avoid deadlocks — never `SELECT FOR UPDATE` on User. | P0 |
| FR-414 | When an order completes/cancels, the listing returns to `active` (via a Celery signal listening for Order status transition) | P0 |
| FR-415 | **Late-webhook precedence (M-18-adjacent)**: if a payment webhook arrives after `payment_timeout_at + grace (5 min)`, the callback returns `200 OK` (idempotent) and a manual-refund Disbursement is automatically created for admin review (rather than auto-firing gateway refund). | P0 |
| FR-416 | **Admin force-cancel** (M-15): `POST /api/v1/admin/orders/{id}/force-cancel/` — manager-only, with required `reason` field; cancels the order **from any non-terminal state** (`pending`, `paid`, `login_pushed`, `login_pushed_stuck`, `in_use`, `asset_verification`, `active_rental`) → `cancelled` and triggers the appropriate refund/forfeit Disbursement per FR-307 (manager's `reason` determines the path). | P0 |
| FR-417 | **Seller force-cancel** (M-15): `POST /api/v1/orders/{id}/seller-cancel/` — seller-only, only valid in `paid` or `login_pushed`; full refund of rent + fee + deposit; listing returns to `active`. (Distinct from the auto seller-no-show cancel in FR-405a#2; this is a seller-initiated manual cancel.) | P0 |

#### Order State Machine

```mermaid
stateDiagram-v2
    [*] --> pending: Buyer creates order
    pending --> paid: Payment confirmed (webhook, atomic row-lock)
    pending --> cancelled: Payment timeout (15 mins) — OR late webhook triggers manual-refund Disbursement
    pending --> cancelled: Admin force-cancel (FR-416)
    pending --> cancelled: Buyer cancels (before payment)

    paid --> login_pushed: Seller Acknowledge (FR-405a)
    paid --> cancelled: Free cancel within 1hr of paid_at
    paid --> cancelled: Admin force-cancel
    paid --> cancelled: Seller no-show — no Acknowledge by login_deadline_at (full refund to buyer)

    login_pushed --> in_use: Both parties confirm login
    login_pushed --> login_pushed_stuck: 1hr deadline expires (no login); CS alert + default Admin fallback
    login_pushed --> cancelled: Admin force-cancel
    login_pushed --> cancelled: Buyer free cancel within 1hr of paid_at

    login_pushed_stuck --> in_use: Delayed login confirmed by both (rental_started_at = login_confirmed_at)
    login_pushed_stuck --> cancelled: Buyer cancels (rent+deposit forfeited to seller, fee to platform)
    login_pushed_stuck --> cancelled: Hard deadline (+24h, configurable) — no recovery (forfeit per FR-307)

    in_use --> asset_verification: 10-min verification window opens
    in_use --> cancelled: Admin force-cancel

    asset_verification --> active_rental: 10 min pass, assets confirmed (no mismatch report)
    asset_verification --> disputed: Asset mismatch reported by buyer (CS alert)
    asset_verification --> cancelled: Asset mismatch CS-confirmed (full refund)

    active_rental --> completed: expires_at + grace period
    active_rental --> cancelled: Buyer cancels (rent+deposit forfeited)
    active_rental --> cancelled: Admin force-cancel
    active_rental --> disputed: Seller reports damage during rental

    completed --> disputed: Seller reports damage within 3 calendar days
    completed --> refunded: 3-calendar-day window expires; Disbursement created (awaits admin approval)

    disputed --> resolved: Manager decision
    disputed --> refunded: Manager decision
    resolved --> refunded: Disbursement approved by admin and executed

    cancelled --> refunded: Disbursement approved by admin and executed
```

---


### FR-500: Payment & Deposit

| ID | Requirement | Priority |
|---|---|---|
| FR-501 | System shall integrate with **WeChat Pay (H5)** and **Alipay (H5)** for all transactions | P0 |
| FR-502 | Buyer selects payment method (WeChat Pay or Alipay) at checkout | P0 |
| FR-503 | Buyer's payment (per the FR-306 total: rent + handling fee + deposit) is collected **at order placement** | P0 |
| FR-504 | Deposit shall be held conforming to the **Gateway Escrow & Deposit Capability Matrix** (§2.4.1) | P0 |
| FR-505 | **All deposit refunds require manual admin approval (C-06)** — the Celery Beat task at `dispute_window_ends_at` creates a `Disbursement` record with `type='deposit_refund'`, `state='pending_approval'`, and `amount=Order.deposit_amount`. Admin reviews in the Disbursement Approval Queue and clicks Approve → the gateway API call is executed. There are **no** pre-approved automated disbursements. | P0 |
| FR-506 | If seller reports account damage within the 3-calendar-day window, no auto-Disbursement is created. CS investigates; if escalated, admin makes a manual decision via `Disbursement` (deposit deduction or full refund) | P0 |
| FR-507 | If seller confirms "No Damage" early, the seller can call `POST /api/v1/orders/{id}/confirm-no-damage/` to short-circuit — system creates the `Disbursement` immediately, **still pending admin approval** | P0 |
| FR-508 | Overtime penalty: after 10-minute grace period, deposit deducted at configurable rates | P0 |
| FR-509 | **Dispute deduction payout (H-03 clarified):** 100% of the **deducted amount** is paid to the seller as compensation for account damage; the **non-deducted remainder** is refunded to the buyer; **forfeited rent** is paid to the seller minus commission. All three legs are separate `Disbursement` records requiring admin approval. | P0 |
| FR-510 | **Seller payout (C-06):** the `seller_payout` `Disbursement` is created at `dispute_window_ends_at` (= `expires_at + 3 calendar days`) on the no-dispute path, immediately on seller `confirm-no-damage` (FR-507), or on `disputed → resolved` (no damage). It **credits `User.balance`** (wallet-ledger model — §10.2; no gateway movement) and requires Manager approval as a **segregation-of-duties control gate** before the credit posts; the seller moves funds out via `POST /api/v1/users/me/withdraw/` (FR-1306, P0), the sole gateway egress. | P0 |
| FR-511 | System shall log all financial transactions in `Transaction` AND all admin actions in `AdminAuditLog` (H-16) | P0 |
| FR-512 | System shall support refund via the original payment method (WeChat Pay refund or Alipay refund) | P0 |
| FR-513 | Deposits shall be strictly **mandatory for all buyers on all orders**; the platform shall not support deposit waivers, credit-score waiving, or trust-score bypasses | P0 |
| FR-514 | CS agents can **manually adjust refund amounts** for violation cases; adjusted amounts are submitted as a `Disbursement` and require admin approval before disbursement (C-06) | P0 |
| FR-515 | **Refund-window cliff (all charge-and-refund orders):** if a `Disbursement` for an order funded via charge-and-refund — WeChat Pay **or** Alipay with `payment_method_fallback='alipay_charge_refund'` (§2.4.1) — is created past that gateway's refund window, the system flags it `requires_offline_refund=True` and admin must execute the refund manually outside the gateway. Windows: WeChat Pay 180 days; Alipay trade-refund `alipay_refund_window_days` (default 365 — Alipay permits `alipay.trade.refund` within ~12 months of the original trade). (Phase 2 rental extensions should re-charge or stay within window.) | P0 |
| FR-516 | **CS adjustment vs auto-refund race (H-26):** when a CS ticket is opened on a `completed` order, system sets `Order.cs_hold_refund=True`. The `dispute_window_ends_at` Celery task checks this flag and aborts the auto-Disbursement creation; it also fires a `T-1h` notification to the CS dashboard before expiry. | P0 |
| FR-517 | **Disbursement auto-create kill switch (§11.5 `kill_switch.disbursement_auto_create`):** when enabled, the `dispute_window_ends_at` task does NOT auto-create the `deposit_refund` Disbursement; it creates a `ManualDisbursementRequest` on the manager dashboard (p95 acknowledgement SLO < 1h, backlog alert). A manager manually creates + approves the Disbursement. | P0 |

---

### FR-600: Chatbox (Server-Side)



| ID | Requirement | Priority |
|---|---|---|
| FR-601 | System shall create a chatbox (chat room) when an order transitions to `paid` | P0 |
| FR-602 | Chatbox participants: **buyer, seller, assigned CS agent (or default Admin user if no CS agent is online)** | P0 |
| FR-603 | Chatbox shall support **text messages** | P0 |
| FR-604 | Chatbox shall support **image sharing** (for QR code screenshots, asset verification evidence) | P0 |
| FR-605 | Chatbox shall support **system messages** (e.g., "Order placed", "Login confirmed", "Asset verification: 10 minutes remaining", "3 hours until expiry"); the system SHALL emit them at order lifecycle transitions (trigger list in FR-1105) and they shall appear in the chatbox for **all order-related events** — not only the enumerated examples or key transitions | P0 |
| FR-606 | Chatbox shall remain active on the frontend for **4 days after order completion** (completed orders) and for **24 hours post-cancellation** (for cancelled/refunded orders), then auto-dissolve (UI removed) | P0 |
| FR-607 | All chat messages shall be **permanently saved in the database** regardless of frontend dissolution (subject to §13 retention windows); the active chatbox shall render a scrollable **full message history** for the duration of FR-606's active window | P0 |
| FR-609 | Chatbox shall deliver messages in **real time** (push over WebSocket, not client polling) — delivery channel per §1.1/P-04, event schema per FR-613/§7 | P0 |
| FR-610 | Images uploaded to chatbox shall be stored on **Alibaba OSS** (prod) or `MEDIA_ROOT` (dev) | P0 |
| FR-612 | Buyer shall have a **"Call Seller to Login"** button that sends a push notification to the seller. **Rate Limiting**: Button call is rate-limited to **maximum once every 5 minutes per order** on the backend | P0 |
| FR-613 | WebSocket events: `chat_message`, `typing_start`, `typing_stop`, `message_read`, `presence`, `system_event`, `pong`, `error` — JSON schema per event documented in §7 | P0 |
| FR-614 | `Message.sequence_no` is the per-room primary key (C-08); client ordering is deterministic and gap-free per room. Insertion mechanics (row lock + `MAX(sequence_no)+1`) are impl detail | P0 |
| FR-615 | Chatroom participants may not view other rooms (H-15 IDOR mitigation). WebSocket authz verifies `user in ChatParticipant(room)`. Reassignments create new ChatParticipant rows with `left_at` for the prior CS. | P0 |

---

### FR-700: Login Push Flow



| ID | Requirement | Priority |
|---|---|---|
| FR-701 | After order is paid, **seller receives a paid-order notification**. A chatbox warning is shown to the buyer post-payment: **"If not logged in within 1 hour, both rent and deposit are strictly non-refundable"** (distinct from the pre-payment checkout warning in FR-408). Seller may then Acknowledge per FR-405a | P0 |
| FR-702 | Buyer uploads QR code screenshot/photo to chatbox | P0 |
| FR-703 | Seller views QR image in chatbox and scans it using the game's login method | P0 |
| FR-704 | Both buyer and seller must **explicitly confirm** login success (Phase 1: REST `POST /orders/{id}/confirm-login/`; Phase 2: a "Confirm Login" button in the chatbox) | P0 |
| FR-705 | Upon dual confirmation (both parties confirm login per FR-704), order transitions per the canonical state machine in §10.3/FR-403 (`login_pushed → in_use`, then `in_use → asset_verification` as a System-scheduled +10-min task); `expires_at` computed per FR-405 Option A | P0 |
| FR-706 | If either party delays confirmation, CS shall intervene (or default Admin if no CS is online in the pool) | P0 |
| FR-707 | QR expiry time is **game-dependent**; retries are coordinated by participants in the chatbox (no hard limit) **(Phase 2 — chatbox/QR relay)** | P0 |

---

### FR-750: Asset Verification

| ID | Requirement | Priority |
|---|---|---|
| FR-751 | After login confirmation, a **10-minute asset verification window** begins | P0 |
| FR-752 | **Guaranteed 10 minutes**: even if buyer logs in at the last minute of the 1-hour window, they get the full 10-minute verification. This is delivered via Option A's `expires_at = login_confirmed_at + 10 min + duration` (FR-405) | P0 |
| FR-754 | System message posted to chatbox: "You have 10 minutes to verify account assets" | P0 |
| FR-755 | Countdown timer for the 10-minute window displayed in the chatbox/order detail | P0 |
| FR-756 | If buyer finds assets **do not match** listing: buyer contacts CS via chatbox with screenshots → **full refund** of rent + handling fee + deposit (`Disbursement` created, awaits admin approval) | P0 |
| FR-757 | CS reviews evidence and submits a `Disbursement` (full refund or partial deduction) for admin approval | P0 |
| FR-758 | If 10 minutes pass with **no report from buyer**, assets are deemed consistent. Order transitions to `active_rental`. **No refund for asset mismatch after this point** | P0 |
| FR-759 | System message at end of verification window: "Verification period ended. Assets confirmed consistent" | P0 |

---

### FR-800: Rental Timer & Expiry

| ID | Requirement | Priority |
|---|---|---|
| FR-801 | Countdown timer displayed in the H5 app for active orders, anchored to the server-canonical `expires_at` (FR-405 Option A) — the client reads `Order.expires_at` rather than computing a separate local countdown | P0 |
| FR-804 | Grace period gates the start of overtime penalties (see §10.1/FR-405 for `grace_expires_at = expires_at + 10 min`; overtime linkage per FR-508/FR-805) | P0 |
| FR-805 | After grace period, overtime deposit deductions apply at system-manager-configured **tiered rates** (per-minute ranges, per `OvertimeConfig`); minutes beyond the highest tier fall back to the configurable catch-all rule (M-10, `catch_all_deduction_percentage`). The deducted amount creates a `Disbursement` (admin approval required). **Overtime ends at the earlier of `max_overtime_minutes` (configurable, default 60 — flag `overtime.max_minutes`) or deposit exhaustion (cumulative deductions reach `deposit_amount`).** On either, the order force-transitions `active_rental → completed`; the buyer is notified of liability and CS + seller are alerted to reclaim the account (seller changes the password). Deductions never make the deposit negative. | P0 |
| FR-806 | Buyer **cannot renew** the same account after rental expires | P0 |
| FR-807 | Rental extension ships DISABLED for 三角洲行动 at launch (Phase-1 default); system manager may enable per game in Phase 2 via §11.5 `rental_extension.<game_id>` / FR-1210. See §9 | P0 |

---

### FR-900: Dispute & Damage Handling

| ID | Requirement | Priority |
|---|---|---|
| FR-901 | After rental ends, a **3-calendar-day dispute window** opens (trigger: `active_rental → completed` at `expires_at + grace`). Window length/formula/UI copy are canonical in §10.1/FR-405 (C-10: `expires_at + timedelta(days=3)`, 72h avg) | P0 |
| FR-902 | Seller can report account damage (loss of non-listed assets, account bans, password changes, other misconduct) via chatbox during the dispute window. Evidence includes screenshots with SHA-256 hashes stored in `DisputeEvidence` (L-06) | P0 |
| FR-904 | If damage reported, CS investigates and submits a `Disbursement` (full refund, partial deduction, or full forfeiture). All require admin approval | P0 |
| FR-905 | If CS cannot resolve, dispute is escalated to system manager via a **ticket** | P0 |
| FR-906 | System manager makes final dispute decision in Django Admin. The decision translates into one or more `Disbursement` records requiring admin approval to execute (C-06) | P0 |
| FR-907 | Dispute outcomes: full deposit refund, partial deduction, full forfeiture — all `Disbursement`-backed and admin-signed-off (H-03 split detailed in FR-509) | P0 |

---

### FR-1000: Customer Service (Polished Status Mechanism)



| ID | Requirement | Priority |
|---|---|---|
| FR-1001 | CS auto-assignment to orders (round-robin over online agents; fallback to default Admin + System Admin on no-online-agent/deadlock) — specified in full in §3.3 (points 4–5) | P0 |
| FR-1002 | System manager can **manually reassign** CS agents to orders in Django Admin; reassignment creates a `CSAssignmentHistory` row (H-15) | P0 |
| FR-1003 | CS agents see only their **assigned orders and chatboxes**; enforced by `CSAssignmentPermission` (filters `Order`/`ChatRoom` by `cs_agent=request.user`) | P0 |
| FR-1004 | CS agents can push stalled login processes via chatbox messages | P0 |
| FR-1005 | CS agents can escalate disputes to system manager by creating a ticket | P0 |
| FR-1006 | CS agents can contact users via phone for urgent issues (PII access policy — M-30: CS can see unmasked phone only with role-aware `to_representation`) | P0 |
| FR-1007 | CS agents can toggle **online/offline** status. **Online tracking uses WebSocket pings (heartbeats) managed via Redis Sorted Sets (ZSET)** in production (see §3.3 for details) | P0 |
| FR-1008 | CS coverage is **24/7** — orders can be placed at any time | P0 |
| FR-1009 | CS agents receive order notifications, login push events, and dispute alerts **through the chatbox WebSocket system** | P0 |
| FR-1010 | Platform shall support up to **4 CS agents handling orders concurrently**; CS schedule model + coverage alert (H-29) | P0 |
| FR-1011 | When a CS agent goes offline (ZSET entry removed), orders assigned to them with no recent activity (no message in last 5 min) are auto-reassigned to the next online agent; if none, default Admin. | P0 |

---


### FR-1100: Notifications

| ID | Requirement | Priority |
|---|---|---|
| FR-1101 | System shall support **browser push notifications** for real-time H5 alerts | P0 |
| FR-1102 | System shall support **WeChat Service Account template messages** for users who follow the official account | P0 |
| FR-1103 | CS agents and managers receive internal notifications **via the platform's chatbox system and browser push** | P0 |
| FR-1104 | System shall use **SMS** for auth verification codes and critical payment notifications | P0 |
| FR-1105 | Notification triggers: new order for seller **and CS** (paid), "Call Seller" button pressed, seller **+ CS** Acknowledge reminder at T-25min, login confirmation, asset verification countdown, 1-hour login deadline warning, 3-hour expiry warning, rental complete, dispute filed, disbursement created (to admin), disbursement approved/rejected (to user) | P0 |
| FR-1107 | "Call Seller to Login" button triggers an **immediate push notification** to the seller | P0 |
| FR-1108 | **All notification dispatch runs on Celery** (N-02 — no `django.tasks`). Per-channel failure handling: browser push 404 → mark token dead; WeChat 43004 → `user.unsubscribed_wechat=True`; SMS receipt status → `NotificationLog.status`; persistent failure → fallback to in-app chatbox system message. Per FR-1109. | P0 |
| FR-1109 | NotificationLog records the `request_id`, delivery status, retry count, and final channel used for every send | P0 |

---

### FR-1200: Django Admin (System Manager)

| ID | Requirement | Priority |
|---|---|---|
| FR-1201 | System manager shall manage all users (view, suspend, assign roles). **At least two managers must be provisioned before go-live** (`deposit_deduction_to_seller` approval requires creator ≠ approver, both Manager — §10.2). First manager is bootstrapped via `manage.py bootstrap_manager <phone> <password>` (M-34); a one-time second `bootstrap_manager` (or `promote_initial_manager`) during initial setup creates manager #2, logged in `AdminAuditLog`. Thereafter, subsequent grants require the two-person rule (an existing manager must approve). | P0 |
| FR-1202 | System manager configures **commission percentage** (default 5%) — see FR-302; scoped per game + service_type per §3.1.5/`CommissionConfig`. | P0 |
| FR-1206 | System manager shall view and resolve escalated dispute tickets | P0 |
| FR-1209 | System manager shall view analytics dashboard: revenue, commission income, handling fee income, active users (DAU/WAU/MAU), order counts, dispute metrics | P0 |
| FR-1210 | System manager shall configure game-specific settings (rental formula, **6-factor exchange rate parameters**, daily depreciation, enable/disable rental extension) via `GameServiceConfig.pricing_config` | P0 |
| FR-1211 | System manager shall manage CS agents and view online/offline status (read-only from CSStateStore) | P0 |
| FR-1212 | System manager shall access **all chatbox histories** (subject to §13 retention) | P0 |
| FR-1214 | System manager shall have full **CRUD** on `GameItem` (equipment catalog) | P0 |
| FR-1215 | System manager shall have full **CRUD** on `Skin` (skin catalog), organized into 3 categories: 枪皮 (Gun Skins), 刀皮 (Knife Skins), 干员红皮 (Operator Red Skins). Each `Skin` carries a `rarity` field with values `standard`, `brick`, or `red`; the 6-factor algorithm's factor 5 ("Brick-tier gun skin", §3.1.1) matches any 枪皮 with `rarity=brick`, and factor 6 (干员红皮) matches any 干员红皮 with `rarity=red`; `standard` is the non-scoring default. | P0 |
| FR-1216 | System manager shall have full **CRUD** on all listing attribute fields per game | P0 |
| FR-1217 | System manager configures the **6-factor exchange rate algorithm**'s five tunable parameters in `GameServiceConfig.pricing_config` — base denominator, penalty-per-missing-factor, high-penalty threshold, high-penalty addition, denominator cap (values & algorithm per §3.1.1) | P0 |
| FR-1218 | System manager shall review and approve **CS-adjusted refund amounts** from violation cases before disbursement | P0 |
| FR-1219 | **Manager REST API (H-18):** `/api/v1/admin/{orders,payouts,listings,analytics,disbursements}/` with `IsManager` permission — manager dashboard SPA / mobile admin surface | P1 |

> **Admin layer conventions (v3.4):** each app's `admin.py` remains minimal — only register models and use `ModelAdmin` classes for `list_display`/`list_filter`/`search_fields`/`readonly_fields` (audit fields `created_at`/`updated_at` readonly); no business logic in admin actions (delegate to `services/`). `GameAdmin` inlines `GameItem` + `Skin`; `GameServiceConfigAdmin` inlines `CommissionConfig` + `OvertimeConfig` so each game's settings appear nested under it. **Django Admin is the Phase-1 bootstrap/interim manager surface;** business-config and admin operations exposed via Django Admin in Phase 1 are re-exposed through the RBAC-gated Manager REST API (FR-1219) / dashboard app (§15) per NOTEs #8/#9.

---

### FR-1300: Personal Center (个人中心)

The Personal Center is the authenticated user's homepage. It provides a unified dashboard, profile management, order management, identity verification, favorite listings, and seller-side tools.

#### FR-1300A: Account Dashboard (我的账户)

| ID | Requirement | Priority |
|---|---|---|
| FR-1301 | System shall generate a **unique 6-digit random display ID** (range `100000`–`999999`) upon user registration, displayed prominently on the profile header. 5-retry collision policy with 7-digit fallback; on 7-digit failure, user creation is rejected with a `SERVER_ERROR` and a background reconciliation task retries (L-03) | P0 |
| FR-1302 | Dashboard header shall show: **nickname** (editable), **display ID**, **avatar**, **account security level indicator** (e.g., low/medium/high based on phone binding + identity verification + password set status) | P0 |
| FR-1303 | Dashboard shall display **我的资产 (My Balance)**: the user's current wallet balance (`User.balance`) in ¥. `balance` is `DecimalField(12,2)` and has `CheckConstraint(balance >= 0)` (L-02) | P0 |
| FR-1304 | Dashboard shall display **上架中商品 (Active Listings Count)**: count of the user's listings with `status = active` | P0 |
| FR-1305 | Dashboard shall display **收藏商品 (Favorites Count)**: count of the user's `FavoriteListing` records | P0 |
| FR-1306 | Dashboard shall provide a **提现 (Withdraw)** entry point for sellers to withdraw earned `User.balance` to their bound WeChat/Alipay. Withdraw is the **sole gateway egress** for seller earnings (wallet-ledger model: `seller_payout` credits the wallet, `withdraw` moves funds out). Gated by SMS re-verification (5-min TTL) and KYC if cumulative withdraw >¥1000 (L-05) | P0 |

> **UserProfile separation (v3.4):** extended profile data — `display_id`, `nickname`, `avatar_url`, `gender`, `real_name`, `id_card_number`, `id_verified_at`, and WeChat binding fields (`wechat_openid`, `wechat_unionid`) — shall live on a separate `UserProfile` (OneToOne) linked to `User`. `User` stays lean (identity + `balance` + auth fields). The §13.2 erasure path scrubs both `User` PII and `UserProfile`; `balance` ledger rows are preserved per §13.1.

#### FR-1300B: Personal Info (个人资料)

| ID | Requirement | Priority |
|---|---|---|
| FR-1311 | User shall be able to update **nickname** | P0 |
| FR-1312 | User shall be able to update **avatar** (upload to Alibaba Cloud OSS in prod, `MEDIA_ROOT` in dev; signed-URL PUT — see FR-1320) | P0 |
| FR-1313 | User shall be able to set/update **gender** (choices: `unknown`, `male`, `female`) | P0 |
| FR-1314 | User shall be able to view their **phone number** (partially masked: `155****2767`); unmasked access requires `IsCS` or `IsManager` permission via role-aware `to_representation` (M-30) | P0 |
| FR-1315 | User shall be able to view their **WeChat binding status** | P0 |

#### FR-1300C: Password Management (密码 management)

| ID | Requirement | Priority |
|---|---|---|
| FR-1321 | User shall be able to **set a login password** if they originally registered via WeChat OAuth (no password at registration) | P0 |
| FR-1322 | User shall be able to **change** an existing login password (requires current password verification). Password change invalidates all refresh tokens issued before `User.password_changed_at` (C-03). | P0 |
| FR-1323 | User shall be able to **reset** a forgotten password via SMS verification code sent to their bound phone number | P0 |
| FR-1324 | Passwords shall be stored using Django's default PBKDF2 hasher | P0 |
| FR-1325 | High-value operations (withdraw, payout phone change, ID card update) require SMS re-verification with 5-min TTL (L-05) | P0 |

#### FR-1300D: File Uploads (Consolidated, M-33)

| Asset | Max Size | Allowed MIME | Pre-Storage Validation | Storage |
|---|---|---|---|---|
| Avatar | 2 MB | `image/jpeg`, `image/png`, `image/webp` | Magic-byte re-verify, EXIF strip, ClamAV scan | OSS (prod) / `MEDIA_ROOT/avatars/` (dev) |
| Chat image | 5 MB | `image/jpeg`, `image/png`, `image/webp` | Magic-byte, EXIF strip, ClamAV | OSS (prod) / `MEDIA_ROOT/chat/` (dev) |
| Listing screenshot | 10 MB | `image/jpeg`, `image/png` | Magic-byte, EXIF strip (GPS), ClamAV | OSS (prod) / `MEDIA_ROOT/listings/` (dev) |
| Dispute evidence | 10 MB | `image/jpeg`, `image/png`, `application/pdf` | Magic-byte, ClamAV, SHA-256 hash (L-06) | OSS (prod) / `MEDIA_ROOT/disputes/` (dev) |

All uploads use **signed-URL PUT** flow: client requests a signed URL from `POST /api/v1/uploads/sign/`, uploads directly to storage, then submits the returned object key. Server never proxies multipart. SVG rejected everywhere.

---

## 6. API Contract

All API responses use the **standard error envelope** on failure:
```json
{ "code": "string_code", "message": "human readable", "details": [...], "request_id": "uuid" }
```
Success responses are flat JSON (resource payload directly). All endpoints accept and return `Content-Type: application/json` and `Accept: application/json`.

All state-changing POSTs accept an `Idempotency-Key: <uuid>` header (M-22). The header is opaque to the server, scoped per-user-per-endpoint, cached for 24h.

All endpoints return rate-limit response headers: `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After` (on 429). All endpoints emit `X-Request-ID` (response header that mirrors the request header or auto-generates a UUID).

### 6.0 CORS / Auth / Versioning

- **CORS (M-35):** explicit allowlist via `CORS_ALLOWED_ORIGINS` env var; no wildcards; `Access-Control-Allow-Credentials=true` only for cookie-auth flows. Preflight cached `CORS_PREFLIGHT_MAX_AGE=86400`.
- **Auth header:** `Authorization: Bearer <access_token>` for all REST endpoints. WebSocket handshake uses first-message payload (see §7).
- **Versioning:** `/api/v1/`. Deprecation: 12-month overlap; new endpoints may set `Deprecation: true` and `Sunset: <date>` headers; breaking changes bump major version.
- **Error mapping:** 400 = `validation_error`; 401 = `auth_required`; 403 = `permission_denied`; 404 = `not_found`; 409 = `conflict` (e.g., listing already reserved, double-idempotency); 422 = `business_rule_violation`; 429 = `rate_limited`; 500 = `internal_error`.
- **Pagination (v3.4):** every list endpoint (`GET` returning a collection) is paginated via `?page=<int>` (default 1) and `?page_size=<int>` (default 20, max 100) using a shared `DEFAULT_PAGINATION_CLASS` from `common/utils/pagination.py`. Applies to §6.2 favorites/orders/wallet, §6.3 games/service-types, §6.4 listings, §6.8 chat rooms/messages, §6.9 tickets, §6.10 cs/agents, §6.12 disbursements, §6.13 admin orders/listings.

### 6.1 Authentication

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/auth/wechat-login/` | WeChat OAuth H5: exchange `code` + `state` for JWT pair (M-31 — state required, single-use, IP-bound) |
| POST | `/api/v1/auth/sms/send/` | Send SMS verification code to phone number. Rate-limited 1/60s/phone, 10/hr/IP |
| POST | `/api/v1/auth/sms/verify/` | Verify SMS code and return JWT pair. 5 fail / 15 min lockout |
| POST | `/api/v1/auth/token/refresh/` | Refresh JWT access token; rotation with reuse detection (C-03) |
| POST | `/api/v1/auth/logout/` | Revoke current refresh token (single device) |
| POST | `/api/v1/auth/revoke-all/` | Revoke all tokens for the user (used by `password_changed_at` flow) |
| GET | `/api/v1/auth/me/` | Returns user from access token claims (sanity check) |

### 6.2 Users (Personal Center & Profiles)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/users/me/` | Get full profile with dashboard stats, security level, role info |
| POST | `/api/v1/users/me/update/` | Update profile fields (`nickname`, `avatar_url`, `gender`). Rate-limited 30/hr |
| POST | `/api/v1/users/me/verify-identity/` | Submit real-name info (`real_name`, `id_card_number`) |
| POST | `/api/v1/users/me/set-password/` | Set login password (for WeChat-OAuth users). Sets `password_changed_at` |
| POST | `/api/v1/users/me/change-password/` | Change existing password (requires `old_password`). Sets `password_changed_at` and revokes all prior tokens |
| POST | `/api/v1/users/me/reset-password/` | Reset password via SMS code. Sets `password_changed_at` |
| POST | `/api/v1/users/me/sms-reverify/` | Re-verify phone via SMS (5-min TTL token) for high-value operations |
| GET | `/api/v1/users/me/favorites/` | List favorite listings (paginated) |
| POST | `/api/v1/listings/{id}/favorite/` | Toggle favorite |
| GET | `/api/v1/users/me/orders/` | List buyer's orders with service type + status filters |
| GET | `/api/v1/users/me/seller-orders/` | List seller's orders |
| GET | `/api/v1/users/me/data-export/` | §13 PIPL/GDPR data export (Art. 20) |
| DELETE | `/api/v1/users/me/` | §13 PIPL/GDPR erasure (Art. 17) — anonymize, preserve ledger |
| GET | `/api/v1/users/me/wallet/` | Balance + transaction history |
| POST | `/api/v1/users/me/withdraw/` | Withdraw balance (P0; requires SMS re-verify; KYC if >¥1000 cumulative) |

#### 6.2.1 Personal Center Response Details

##### GET `/api/v1/users/me/`
**Response Payload (Authenticated):**
```json
{
  "id": "d3b07384-d113-4ec5-a5d7-be92160d5bfa",
  "display_id": 72323,
  "phone": "155****2767",
  "nickname": "用户72323",
  "avatar_url": "https://img.example.com/avatars/default.png",
  "gender": "unknown",
  "balance": "0.00",
  "id_verified": false,
  "id_verified_at": null,
  "password_set": false,
  "wechat_linked": true,
  "phone_verified": true,
  "security_level": "medium",
  "active_listings_count": 0,
  "completed_orders_count": 8,
  "favorites_count": 0,
  "roles": ["user"],
  "created_at": "2026-05-27T17:58:43Z"
}
```

##### POST `/api/v1/users/me/verify-identity/`
**Request Payload:**
```json
{ "real_name": "张三", "id_card_number": "110101199003072345" }
```
**Response Payload (Success):**
```json
{
  "code": "identity_verified",
  "message": "Real-name verification successful",
  "data": { "real_name": "张*", "id_card_number": "**************2345", "id_verified": true, "id_verified_at": "2026-05-27T21:32:52Z" }
}
```

#### 6.2.2 Order Query Parameters (Buyer & Seller)

| Parameter | Type | Description |
|---|---|---|
| `service_type` | String | Phase 1: `rental` only (`boosting`/`companion` deferred to Phase 2 — §9) |
| `status` | String | `all` (default), `pending_payment`, `in_transaction`, `completed`, `cancelled`, `refunded`, `after_sales` (aligned to the FR-403A tab↔status map) |
| `page` | Integer | Default 1 |
| `page_size` | Integer | Default 20, max 100 |

### 6.3 Games & Service Types

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/games/` | List active games |
| GET | `/api/v1/games/{id}/` | Game detail with available service types |
| GET | `/api/v1/service-types/` | List all active service types |
| GET | `/api/v1/games/{game_id}/services/{service_type_code}/` | Get GameServiceConfig (includes `attribute_schema`) |

> **Data model (§15):** `ServiceType` is a first-class lookup model (`rental`, `boosting`, `companion`/陪玩, `account_trading`/账号买卖). `GameServiceConfig` is the explicit **Game ↔ ServiceType many-to-many junction** — `unique(game_id, service_type_id)` — carrying that cell's `attribute_schema`, `pricing_config`, `deposit_bounds`, and `version` (FR-215). Game-level reference data (`GameItem`, `Skin`) FK→`Game`; cell-level config (`CommissionConfig`, `OvertimeConfig`) FK→`GameServiceConfig`.

### 6.4 Listings

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/listings/` | List active listings. Filters: `game_id`, `service_type_code`, `server`, `login_method`, `face_verified`, `deposit_min`, `deposit_max`, `rent_min`, `rent_max`, plus `attr__key__op=value` per §6.4.1. Sorting: `?sort=-published_at` (default), `?sort=rent_amount`, `?sort=-deposit_amount`. Full-text: `?q=`. Combinator: `?attr__and=true` (default) |
| GET | `/api/v1/listings/{id}/` | Listing detail (excludes seller phone for non-CS/Admin) |
| POST | `/api/v1/listings/` | Create listing (seller) |
| POST | `/api/v1/listings/{id}/update/` | Update listing (only in `draft`/`pending_review`) |
| POST | `/api/v1/listings/{id}/suspend/` | Suspend an active listing (FR-213) |
| POST | `/api/v1/listings/{id}/reactivate/` | Reactivate a suspended listing (FR-213) |
| POST | `/api/v1/listings/{id}/unarchive/` | Unarchive a previously archived listing (FR-213) |
| POST | `/api/v1/listings/{id}/archive/` | Archive listing (seller) |
| GET | `/api/v1/listings/my/` | Seller's own listings |

#### 6.4.1 Listing Search & Filtering Specifications

* **Static params:** `game_id`, `service_type_code`, `server`, `login_method`, `face_verified`, `deposit_min/max`, `rent_min/max`, `sort`, `q` (full-text on `title`), `page`, `page_size`.
* **Dynamic params:** `attr__[key]__[op]=[value]`; ops: `exact`, `gte`, `lte`, `icontains`. Combinator: default AND across all attr filters; `?attr__or=true` switches to OR.
* **Geo:** `?near=lat,lng&radius_km=50` (post-MVP; not in Phase 1).
* **`face_verified` filter:** inert in Phase 1 — face-ID verification is deferred to Phase 2 (§9); the parameter is accepted but returns all listings until the face-verification FR ships. No backing field exists while §5 (data model) remains deleted; the field is (re)introduced with the Phase-2 face-ID FR.

### 6.5 Commission Config

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/config/commission/` | Get current commission and handling fee rates (public) |

### 6.6 Orders

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/orders/` | Create order (buyer) — includes `payment_method`; requires `Idempotency-Key` |
| GET | `/api/v1/orders/` | List user's orders (same params as §6.2.2) |
| GET | `/api/v1/orders/{id}/` | Order detail with timer info, asset verification status |
| POST | `/api/v1/orders/{id}/acknowledge/` | **Seller Acknowledge (FR-405a, C-12)** — transitions `paid → login_pushed` |
| POST | `/api/v1/orders/{id}/confirm-login/` | Confirm login (buyer or seller) |
| POST | `/api/v1/orders/{id}/report-asset-mismatch/` | Report asset mismatch during verification (buyer) |
| POST | `/api/v1/orders/{id}/report-damage/` | Report account damage (seller) |
| POST | `/api/v1/orders/{id}/confirm-no-damage/` | Seller confirms no damage early (FR-507) |
| POST | `/api/v1/orders/{id}/cancel/` | Cancel order (buyer) — refund per FR-307 |
| POST | `/api/v1/orders/{id}/seller-cancel/` | Seller force-cancel (FR-417) |
| POST | `/api/v1/orders/{id}/call-seller/` | Trigger "Call Seller" notification |

### 6.7 Payments

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/payments/wechat-notify/` | WeChat Pay callback (webhook). Idempotent on `external_transaction_id`. IP-whitelisted, signature-verified, timestamp-window checked |
| POST | `/api/v1/payments/alipay-notify/` | Alipay callback (webhook). Same guarantees |
| GET | `/api/v1/payments/orders/{id}/status/` | Payment status for an order |

### 6.8 Chat

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/chat/rooms/` | List all chat rooms for current user |
| GET | `/api/v1/chat/rooms/{order_id}/` | Get chat room info |
| GET | `/api/v1/chat/rooms/{order_id}/messages/` | Get message history (paginated, ordered by `sequence_no`; supports `?since=<seq>` for reconnect — M-25) |
| POST | `/api/v1/chat/rooms/{order_id}/messages/` | Send message (REST fallback) |
| POST | `/api/v1/chat/rooms/{order_id}/upload-image/` | Upload image to chat (signed-URL flow) |
| POST | `/api/v1/chat/rooms/{order_id}/call-seller/` | Trigger "Call Seller" notification (same as order endpoint) |

### 6.9 Tickets (CS & Manager)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/tickets/` | Create escalation ticket (CS) |
| GET | `/api/v1/tickets/` | List tickets (CS sees own; manager sees all) |
| POST | `/api/v1/tickets/{id}/resolve/` | Update/resolve ticket (Manager) |

### 6.10 CS Status

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/cs/status/` | Toggle online/offline status (CS agent) |
| GET | `/api/v1/cs/status/` | Get current status (CS agent) |
| GET | `/api/v1/cs/agents/` | List CS agents (manager) — returns `display_id`, `is_active`, online state from CSStateStore |

### 6.11 Uploads (Signed URL — M-29)

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/uploads/sign/` | Returns signed PUT URL for direct-to-storage upload; payload: `{purpose, content_type, size_bytes}` |

### 6.12 Disbursements (Manager)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/admin/disbursements/` | List Disbursement queue (filter by `state`, `type`, `created_after`) |
| GET | `/api/v1/admin/disbursements/{id}/` | Detail |
| POST | `/api/v1/admin/disbursements/{id}/approve/` | Approve and execute (gateway call for gateway-moving types; wallet credit for seller-bound payouts) |
| POST | `/api/v1/admin/disbursements/{id}/reject/` | Reject with `reason` |

### 6.13 Manager REST API (H-18, P1)

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/admin/orders/` | Manager view of all orders |
| POST | `/api/v1/admin/orders/{id}/force-cancel/` | Manager force-cancel (FR-416) |
| GET | `/api/v1/admin/analytics/` | Manager analytics dashboard (DAU/WAU/MAU, revenue, disputes) |
| GET | `/api/v1/admin/listings/pending/` | Listing approval queue |
| POST | `/api/v1/admin/listings/{id}/approve/` | Approve listing |
| POST | `/api/v1/admin/listings/{id}/reject/` | Reject listing |

---

## 7. WebSocket Events (Server-Side)



### 7.1 Connection
```
ws://<host>/ws/chat/<order_id>/
```
**Authentication Standard:** first-message payload handshake `{"type": "authenticate", "token": "<JWT>"}` within 5 seconds; failing returns code `4401`. Reconnect: client sends `{"type": "resume", "token": "<JWT>", "last_sequence_no": N}` to receive a backlog of messages with `sequence_no > N` (M-25). Token rotation over WS: client may re-auth at any time; on token expiry the server sends `{"type": "error", "code": "auth_expired"}` and closes 4401.

### 7.2 Event Schema

All events are JSON objects with a `type` field. Server → client and client → server are noted per event.

| Type | Direction | Payload | Notes |
|---|---|---|---|
| `authenticate` | C → S | `{type, token}` | Required within 5s of connect |
| `resume` | C → S | `{type, token, last_sequence_no}` | Reconnect backlog (M-25) |
| `chat_message` | C → S / S → C | `{type, content, client_msg_id}` / `{type, room_id, sequence_no, sender_id, content, type: 'text'|'image', image_url?, created_at, client_msg_id?}` | `client_msg_id` is the client's idempotency key for the message — server echoes it back so the client can de-dup on reconnect |
| `typing_start` / `typing_stop` | both | `{type}` | Ephemeral; not persisted |
| `message_read` | C → S / S → C | `{type, sequence_no}` / `{type, sequence_no, reader_id}` | Marks a message as read up to a sequence |
| `presence` | S → C | `{type, user_id, online: bool}` | Server-broadcast on join/leave/heartbeat change |
| `system_event` | S → C | `{type, event_code, message, metadata}` | e.g., `order.paid`, `order.acknowledged`, `order.login_confirmed`, `asset_verification.start`, `asset_verification.end`, `rental.expiry_warning`, `disbursement.created` |
| `disbursement_notification` | S → C (admin role) | `{type, disbursement_id, order_id, type, amount, state}` | Pushed to all online admin WebSockets |
| `ping` / `pong` | both | `{type, ts}` | 30s heartbeat |
| `error` | S → C | `{type, code, message}` | e.g., `validation_error`, `auth_expired`, `rate_limited`, `not_authorized` |

### 7.3 WebSocket Reconnect / Resume

Client stores `last_sequence_no` per room in local storage. On reconnect, client sends `resume` with `last_sequence_no`. Server replays all `Message` rows with `sequence_no > last_sequence_no`, then resumes live. Client de-dups on `client_msg_id`.

---

## 8. Non-Functional Requirements

### NFR-1: General Async Task Fallback Policy (Critical Robustness)

Every asynchronous workflow (payment verification, geo-IP resolution, notification dispatch, timer tasks) must define a safe, instantaneous fallback, documented as `primary → secondary → tertiary → final-state` (e.g. payment webhook → gateway API retry → manual-refund Disbursement; geo-IP → cached login geo → platform default; CS assign → round-robin → default Admin → System Admin).

- **Geo-IP fallback** → §3.2 (Province/City Default & Fallback).
- **Notification dispatch fallback**: channel failure or timeout (>3s) → log `NotificationLog.status='failed'`, retry (max 3 attempts, exponential backoff with jitter), originating HTTP request unaffected → FR-1108.
- **Timer fallback**: Celery timer tasks perform a DB state check at initiation — they evaluate actual timestamps (e.g. `order.seller_ack_deadline_at < current_time`) rather than relying on exact schedule execution times → FR-405 / §10.1.
- **Heavy-work offload (platform rule, v3.4):** any operation that may exceed ~500ms or call an external gateway/IO-bound service (payment creation, gateway refund, OSS upload signing, SMS, geo-IP) runs on Celery — never inline in an API request.
- **Retry/backoff (platform rule, v3.4):** the notification retry policy (max 3 attempts, exponential backoff with jitter) applies to all Celery tasks (payment webhooks, geo-IP resolution, disbursement creation).

### NFR-2: Performance & Reliability Target
- API response time (p95) < 500ms
- WebSocket message delivery latency (p95) < 200ms **(Phase 2 — no `ws://` endpoints in Phase 1)**
- Concurrent WebSocket connections: Support 500+ simultaneous chatroom connections **(Phase 2)**.
- Message persistence: Permanent (subject to §13 retention); database records never hard-deleted.

### NFR-3: Security
Canonical security spec lives in §11.2 (Security, Durability & Key Custody), §11.6 (Webhook Security), §6.0 (CORS/Auth/Versioning), and §7 (WebSocket). Two cross-cutting constraints stated here:
- **HTTP method whitelist** is per-viewset (DRF default); no global GET-and-POST-only middleware (H-13)
- `Authorization: Bearer <token>` is the only auth scheme; sensitive payloads never in URL params
- **Resource ownership scoping (anti-IDOR, v3.4):** "my" resources (profile, orders, favorites, wallet, listings, chat rooms [P2]) MUST be derived server-side from the authenticated token (`request.user`) — never from a client-supplied query/path param such as `?user_id=`. Enforced via `common/permissions/scoped.py` ownership checks (FR-615 [P2], FR-1003 [P2]).

(JWT lifetimes/revocation → FR-105/FR-109 + §10.1; AES-256-GCM ID-card → §11.2; payment callbacks → §11.6; CORS → §6.0; WebSocket auth/resume/de-dup → §7.)

### NFR-4: Database Standards (v3.4)
- **Engine:** PostgreSQL in production; SQLite permitted in dev/CI only (§1.2).
- **Indexes:** every frequently-queried field used in list filters, sort, joins, or partial-unique constraints (e.g., `Order.buyer_id`/`seller_id`/`status`, `Listing.account_hash` partial-unique, `Message.room_id`/`sequence_no`) shall be indexed.
- **Primary keys:** public-facing resources (`Order`, `Transaction`, `Disbursement`, `Listing`, `Ticket`, `User`) use `UUIDField` (v4); internal/catalog/audit models use `BigAutoField`.
- **Soft delete:** critical data is never hard-deleted on the operational path (§13 — `Order`/`Listing`/`Deposit` permanent; PII anonymized). Ephemeral tables (`JWTRevocation`, `IdempotencyKey`, `NotificationLog`, `ListingReservation`) are hard-deleted only by retention sweeps per §13.1.
- **Migrations:** one migration per change, reviewed in PRs; dynamic-attribute changes are versioned via `GameServiceConfig.version` (FR-215).

---

## 9. Out of Scope (Phase 2)
- **Real-time chatbox (FR-600, FR-601–FR-615) + Django Channels / WebSocket layer (§7)** — Phase 1 substitutes: REST order actions (§6.6) + notifications (FR-1100); system messages delivered via browser push / WeChat Service Account / SMS. See §17.
- **Login-push QR relay (FR-702/703)** — Phase 2 (ships with the chatbox). Phase 1 login coordination is out-of-band (WeChat/phone); the platform records dual confirm-login via REST only. See §17.3.
- **Customer Service agent system (FR-1000, FR-1001–FR-1011) + CS online-status tracking (§3.3)** — Phase 1: disputes / asset-mismatch reports resolve via the **system manager** directly (REST `/report-damage/`, `/report-asset-mismatch/` + Disbursement approval queue). See §17.
- Face ID verification (Megvii integration during transactions); the `face_verified` listing filter (§6.4) is inert until this ships.
- Mid-session rental extension.
- Multi-attribute geo-distance search.
- Mobile admin app (REST endpoints in 6.13 are the bridge; UI is P1).
- **Multi-game onboarding** — the `Game`/`GameServiceConfig` abstraction (§15) supports any number of games; onboarding CSGO / Overwatch is a Phase-2 **data** operation (no new code).
- **Non-rental service types** — `陪玩` (companion) and `账号买卖` (account trading); shipped as `ServiceType` rows + `apps/services/<service>/` strategy packages (§15). Note: `账号买卖` is a permanent sale requiring its **own order lifecycle** (not the §10.3 rental FSM — no deposit-return, no rental timer, no dispute window). `boosting` retained in the enum for forward-compat. Phase 1 is `rental` only (§6.2.2).

---

## 10. Single Sources of Truth (Critical Reconciliations)

### 10.1 Timer & SLA Authority

| Timer | Anchor | Value | Source |
|---|---|---|---|
| Payment window | `created_at` | + 15 min | FR-405, Order.payment_timeout_at |
| Payment webhook grace | `payment_timeout_at` | + 5 min | FR-415 |
| Seller Acknowledge | `paid_at` | + 30 min | FR-405a, Order.seller_ack_deadline_at |
| Login window | `paid_at` | + 1 hour | FR-405, Order.login_deadline_at |
| Asset verification | `login_confirmed_at` | + 10 min | FR-405, Order.asset_verification_ends_at |
| **Rental expiry (Option A)** | `login_confirmed_at` | **+ 10 min + rental_duration_days** | FR-405 (C-02), Order.expires_at |
| Grace period | `expires_at` | + 10 min | Order.grace_expires_at |
| Overtime cap | `grace_expires_at` | + `max_overtime_minutes` (default 60) | FR-805 |
| Login-push-stuck hard deadline | `paid_at` | + 24h (configurable, flag `login_stuck.hard_deadline_hours` default 24) | FR-407, §10.3 |
| **Dispute window (3 calendar days)** | `expires_at` | **+ timedelta(days=3)** | FR-405 (C-10), Order.dispute_window_ends_at |
| Seller payout (no-dispute) | `dispute_window_ends_at` | — | FR-510 |
| Refund-window cliff (WeChat) | `paid_at` | + 180 days | FR-515 |
| Refund-window cliff (Alipay charge-refund) | `paid_at` | + `alipay_refund_window_days` (default 365) | FR-515 |
| LoginGeoLog retention | `created_at` | + 12 months | §13 |
| Transaction retention | `created_at` | + 7 years | §13 |
| Message retention | `created_at` | + 24 months then anonymize | §13 |
| DisputeEvidence retention | `created_at` | + 3 years | §13 |
| IdempotencyKey TTL | `created_at` | + 24 hours | §6.0 |
| ListingReservation TTL | `created_at` | + 15 minutes | FR-413 |
| JWT refresh lifetime | `iat` | + 7 days | FR-105 |
| JWT access lifetime | `iat` | + 15 min | FR-105 |

### 10.2 Approval Authority Matrix (C-06 — all disbursements require manual admin approval)

| Disbursement Type | Trigger | Auto-Create? | Admin Approval? | Approver |
|---|---|---|---|---|
| `deposit_refund` (no dispute after 3 days) | Celery at `dispute_window_ends_at` (if `cs_hold_refund=False`) | Yes (state=`pending_approval`) | **Required** | Manager |
| `deposit_refund` (early no-damage) | `POST /orders/{id}/confirm-no-damage/` | Yes (state=`pending_approval`) | **Required** | Manager |
| `deposit_refund` (asset mismatch) | CS submits via ticket resolution | Yes (state=`pending_approval`) | **Required** | Manager |
| `deposit_deduction_to_seller` | Manager decision on dispute | Yes (state=`pending_approval`) | **Required** (creator ≠ approver) | Manager |
| `seller_payout` (no dispute) | Celery at `dispute_window_ends_at` (or `confirm-no-damage` / `disputed → resolved`) | Yes (state=`pending_approval`) | **Required** | Manager |
| `rent_refund` (free cancel ≤1hr) | Buyer cancellation | Yes (state=`pending_approval`) | **Required** | Manager |
| `cancellation_payout_to_seller` | Same as forfeit | Yes (state=`pending_approval`) | **Required** | Manager |
| `handling_fee_refund` (full-refund cases) | Buyer free-cancel ≤1hr / seller no-show / asset-mismatch | Yes (state=`pending_approval`) | **Required** | Manager |
| `handling_fee_retained` | Informational; no gateway call | Yes (state=`pending_approval`, executed immediately on creation since no money moves) | Not required | System |

> **No pre-approved automated disbursements.** Every **gateway-moving** leg waits for an admin click. The only "auto" is the Celery task that **creates** the Disbursement record; the gateway call requires `approve` from a Manager. **Ledger-only records** (`handling_fee_retained` — no gateway movement) execute on creation. **Money model (wallet-ledger):** all seller-bound Disbursements (`seller_payout`, `cancellation_payout_to_seller`, `deposit_deduction_to_seller`) **credit `User.balance`** — a reversible wallet entry that moves NO gateway money, yet still requires Manager approval as a **segregation-of-duties control gate** before the credit posts. The seller moves funds out only via `withdraw` (FR-1306, P0), the sole gateway egress. **Segregation of duties:** `deposit_deduction_to_seller` additionally enforces creator ≠ approver (both Manager), requiring ≥2 managers (FR-1201).

### 10.3 Order State Machine — Canonical Transitions

| From | To | Trigger | Actor | Preconditions | Side Effects |
|---|---|---|---|---|---|
| `*` | `pending` | `POST /orders/` | Buyer | Auth, ≤2 active + ≤1 pending, listing active | Insert `ListingReservation`; fire seller notification |
| `pending` | `paid` | Payment webhook | System | `status='pending'`, inside `transaction.atomic()` with `SELECT FOR UPDATE` on Order; idempotency check on `external_transaction_id` | Schedule `seller_ack_deadline` + `login_deadline` tasks; `paid_at` set; notify seller |
| `pending` | `cancelled` | 15-min sweep | System | `payment_timeout_at < now`, no successful webhook | Delete `ListingReservation`; no Disbursement |
| `pending` | `cancelled` | Late webhook after `payment_timeout_at + grace` | System | Webhook arrives past grace | `200 OK` idempotent; create manual-refund Disbursement (FR-415) |
| `pending` | `cancelled` | Buyer | Buyer | `created_at` ≤ 15 min | Delete `ListingReservation`; no Disbursement |
| `pending` | `cancelled` | `POST /admin/orders/{id}/force-cancel/` | Manager | Reason required | Creates refund Disbursement if payment exists |
| `paid` | `login_pushed` | `POST /orders/{id}/acknowledge/` | Seller | `status='paid'`, `seller_ack_deadline_at` not yet (else still allowed but flagged) | `login_pushed_at` set; fire buyer notification |
| `paid` | `cancelled` | Buyer | Buyer | `now < login_deadline_at` | Create `rent_refund` + `handling_fee_refund` + `deposit_refund` Disbursements; ListingReservation deleted; listing returns to `active` |
| `paid` | `cancelled` | Celery at `login_deadline_at` | System | `login_pushed_at IS NULL` — seller never acknowledged (**seller no-show**) | Full refund to buyer (`rent_refund` + `handling_fee_refund` + `deposit_refund`); listing returns to `active`; seller flagged in `AdminAuditLog` |
| `login_pushed` | `in_use` | Both parties confirm | System | `login_confirmed_at` set | `expires_at` computed (Option A) |
| `login_pushed` | `cancelled` | Buyer | Buyer | `now < login_deadline_at` (free cancel within 1hr of `paid_at`) | Create `rent_refund` + `handling_fee_refund` + `deposit_refund`; ListingReservation deleted; listing returns to `active` |
| `login_pushed` | `login_pushed_stuck` | Celery at `login_deadline_at` | System | `login_pushed_at IS NOT NULL` AND `login_confirmed_at IS NULL` (buyer no-show) | Fire CS escalation (fallback: default Admin) |
| `login_pushed_stuck` | `in_use` | Both parties confirm (delayed) | System | Same as above | Same as above |
| `login_pushed_stuck` | `cancelled` | Buyer | Buyer | Forfeit per FR-307 | Create `cancellation_payout_to_seller` + `handling_fee_retained` Disbursements |
| `login_pushed_stuck` | `cancelled` | Celery at `paid_at + 24h` (configurable) | System | No recovery (hard terminal deadline) | Forfeit per FR-307 (same Disbursements as buyer-cancel) |
| `in_use` | `asset_verification` | System | System | `login_confirmed_at` set | Schedule `asset_verification_end` task at +10 min |
| `asset_verification` | `active_rental` | Celery at `asset_verification_ends_at` | System | No `report-asset-mismatch` filed | Schedule `rental_expiry` task at `expires_at` |
| `asset_verification` | `disputed` | `POST /orders/{id}/report-asset-mismatch/` | Buyer | With evidence | CS ticket created |
| `asset_verification` | `cancelled` | CS-confirmed mismatch (ticket resolution) | System/CS | CS confirms buyer evidence | Create full-refund Disbursements (`rent_refund` + `handling_fee_refund` + `deposit_refund`); listing returns to `active` |
| `active_rental` | `completed` | Celery at `expires_at + grace` | System | | Schedule `dispute_window_end` task at `+3d` |
| `active_rental` | `cancelled` | Buyer | Buyer | Forfeit per FR-307 | Create `cancellation_payout_to_seller` + `handling_fee_retained` |
| `active_rental` | `disputed` | `POST /orders/{id}/report-damage/` (during rental) | Seller | Within rental period, with evidence | Set `cs_hold_refund=True`; create CS ticket |
| `completed` | `disputed` | `POST /orders/{id}/report-damage/` | Seller | Within dispute window, with evidence | Set `cs_hold_refund=True`; create CS ticket |
| `completed` | `refunded` | Celery at `dispute_window_ends_at` | System | `cs_hold_refund=False` | Create `deposit_refund` Disbursement (admin approval) |
| `disputed` | `resolved` | Manager decision via ticket | Manager | | Create Disbursement(s) per decision |
| `disputed` | `refunded` | Manager decision (direct refund) | Manager | Dispute resolved as direct buyer refund | Create buyer-refund Disbursement(s); approve executes |
| `resolved` | `refunded` | Admin Disbursement approval | Manager | Approve action executes gateway | Order → `refunded` |
| `cancelled` | `refunded` | Admin Disbursement approval | Manager | Approve action executes gateway | Order → `refunded` |

> **Admin force-cancel (FR-416):** valid from any non-terminal state (`pending`, `paid`, `login_pushed`, `login_pushed_stuck`, `in_use`, `asset_verification`, `active_rental`) → `cancelled`; refund vs forfeit per FR-307 (manager's `reason` determines); recorded in `AdminAuditLog`.

### 10.4 Financial Verbs Glossary (H-03)

| Term | Meaning | Used In |
|---|---|---|
| **Refund** | Money returned to the buyer (rent / handling fee / deposit / any combination) | FR-307, FR-505, FR-515 |
| **Forfeit** | Money the buyer is not entitled to — passes to the seller (rent) or platform (handling fee) | FR-307, FR-411, FR-509 |
| **Deduct** | Amount subtracted from a frozen deposit; the deducted amount is paid to the seller as compensation; the remainder (if any) is refunded to the buyer | FR-509, FR-906 |
| **Payout** | Money sent to the seller (rent × (1 − commission) for normal flow, or forfeit amount, or deducted deposit amount) | FR-510, FR-509, FR-906 |
| **Disbursement** | The single ledger-anchored record of any money-moving action above; requires admin approval (C-06) | All |

### 10.5 FK on_delete Policy

| FK Type | Policy | Examples |
|---|---|---|
| Audit / financial | `PROTECT` | Order.buyer, Order.seller, Order.listing, Order.cs_agent, Transaction.order, ChatRoom.order, Disbursement.order, Disbursement.recipient, AdminAuditLog.actor, OrderStatusEvent.order, Message.room, DisputeEvidence.order, CSAssignmentHistory.order |
| Actor (who did it) | `SET_NULL` | Ticket.resolved_by, Ticket.created_by, Disbursement.created_by, Disbursement.approved_by, CSAssignmentHistory.assigned_by, LoginGeoLog.user (audit-grade exceptions noted) |
| Log / ephemeral | `CASCADE` | JWTRevocation.user, IdempotencyKey.user, NotificationLog.user, ListingReservation.order |
| Listing ↔ user | `PROTECT` | Listing.seller, FavoriteListing.user, FavoriteListing.listing |

> **No hard `user.delete()`.** The §13 erasure path sets `is_anonymized=True`, scrubs PII, and relies on `SET_NULL` actor FKs to render the user unattributable in operational views.

---

## 11. Observability, Security/DR, and Operational Standards

### 11.1 Observability

- **Error tracking:** Sentry SDK in Django + Celery, release tagging, PII scrub (`before_send` strips `id_card_number`, `phone`, JWT, `Idempotency-Key`).
- **Metrics:** `django-prometheus` exposes `/metrics`. Celery Prometheus exporter publishes queue depth, task latency p50/p95, per-task success/failure rate, webhook success rate, deposit-refund-task lag (time from `dispute_window_ends_at` to Disbursement creation), ZSET active-CS count. Per-route HTTP p50/p95/p99 via `X-Response-Time` middleware.
- **Logging:** JSON logs with `request_id` (set by `RequestIDMiddleware`; propagated to Celery via `task.request.stack` and to WebSocket via `scope['request_id']`). 30-day retention; shipped to ELK or Loki.
- **SLOs / burn-rate alerts:**
  - HTTP API p95 < 500ms; burn-rate alert at 2× for 1h or 1× for 6h
  - WS message delivery p95 < 200ms
  - Payment webhook success > 99.9% over rolling 1h AND 6h
  - Deposit auto-Disbursement task lag p95 < 15 min after `dispute_window_ends_at`
  - No CS online (ZSET empty) > 2 min → page on-call (H-29)
- **Synthetic checks:** every 60s, hit stub endpoints for WeChat Pay / Alipay / SMS / WeChat Service Account; alert on >1 fail / 5 min.
- **Celery Beat heartbeat:** a meta-task writes a "last successful run" timestamp per beat schedule; alert if any schedule missed by > 2× its interval.
- **Dashboards (Grafana, v3.4):** a Grafana instance consumes the Prometheus `/metrics` endpoint and the ELK/Loki log store for ops dashboards (HTTP p50/p95/p99 per route, Celery queue depth + task latency, webhook success rate, ZSET active-CS count [P2]).
- **Tracing (OpenTelemetry, v3.4):** OTel instrumentation propagates the `request_id` trace across Django → Celery → WebSocket (P2), exported to the configured trace backend.

### 11.2 Security, Durability & Key Custody

- **Database backup:** PostgreSQL continuous WAL archiving to Alibaba OSS (`pg_basebackup` nightly + WAL streaming); RPO ≤ 5 min, RTO ≤ 1 h. Quarterly restore drill. SQLite in dev is file-backed with no formal backup.
- **Redis durability:** AOF every-sec + at least 1 replica (prod). Dev in-memory.
- **AES-256-GCM data key (ID card):** Aliyun KMS (prod) holds the Customer Master Key (CMK); per-row Data Encryption Keys (DEK) are envelope-encrypted. Annual KEK rotation, re-wrap on every access pattern change. Dev uses a static key in `local.py` with a console warning at startup.
- **Payment signing keys:** WeChat Pay / Alipay private keys mounted via a secrets manager (Aliyun KMS Secrets or HashiCorp Vault); never in `.env`. Dev stubs have no real keys.
- **Object storage durability:** OSS 99.999999999% (eleven 9s) durability by Alibaba SLA.
- **Geo-redundancy:** Phase 1 single-region same-AZ; Phase 2 cross-region warm-standby with runbook + gameday cadence (deferred to Phase 2).
- **Transport & secrets hardening (v3.4):** HTTPS enforced in prod (`SECURE_SSL_REDIRECT=True`, HSTS `SECURE_HSTS_SECONDS=31536000` w/ `INCLUDE_SUBDOMAINS`+`PRELOAD`, `SECURE_PROXY_SSL_HEADER` set; dev may stay HTTP). All environment-varying values (`DATABASES`, Redis/Celery broker URLs, `SECRET_KEY`, CORS allowlist, signing keys) loaded from environment variables via `django-environ`/`python-decouple`; never hardcoded. `.env` listed in `.gitignore` (only `.env.example` committed); settings split `config/settings/{base,dev,prod,test}.py`. Payment signing keys via Aliyun KMS Secrets / Vault (above), never `.env`. CSRF enabled for any session/cookie flow; API token endpoints are JWT-only (NFR-3).

### 11.3 DR Runbooks (in `docs/runbooks/`)

- `payment_key_rotation.md` — overlap window procedure when WeChat/Alipay rotates signing keys
- `manual_refund.md` — admin procedure for offline WeChat refund (>180 days)
- `cs_deprovisioning.md` — bulk CS offboarding: ZSET cleanup, assignment history close-out, role revoke
- `db_pitr_restore.md` — PITR restore steps + RTO verification

### 11.4 Rate Limit Table (H-23)

| Endpoint / Action | Limit | Scope | Backend |
|---|---|---|---|
| `POST /auth/sms/send/` | 1 / 60s, 10 / hour | per phone + per IP | Redis (prod) / LocMem (dev) |
| `POST /auth/sms/verify/` | 5 fails / 15 min → 30 min lockout | per phone | Redis + DB counter |
| `POST /auth/wechat-login/` | 10 / 15 min | per IP | Redis |
| `POST /auth/token/refresh/` | 60 / hour | per user | Redis |
| `POST /orders/` | 10 / hour | per user | Redis |
| `POST /listings/` | 20 / day | per seller | Redis |
| `POST /chat/.../call-seller/` | 1 / 5 min | per (user, order) | Redis |
| `POST /chat/.../messages/` | 30 / min | per (user, room) | Redis + WS consumer |
| `POST /users/me/withdraw/` | 5 / day | per user | Redis |
| `POST /users/me/update/` | 30 / hour | per user | Redis |
| WebSocket message send | 30 / min | per (user, room) | Channels middleware |

### 11.5 Feature Flags (L-07)

`FeatureFlag(code, is_enabled, scope, payload_json)` with Redis cache. Minimum flags: `wechat_pay.enabled`, `alipay.enabled`, `maintenance`, `rental_extension.<game_id>`, `kill_switch.disbursement_auto_create`, `overtime.max_minutes`, `alipay_refund_window_days`. All flags have a Redis-backed default and a Django Admin UI.

### 11.6 Webhook Security (H-32)

Payment webhooks must satisfy all: (a) gateway signature verification (RSA/ECDSA), (b) IP whitelist (WeChat Pay / Alipay published ranges), (c) timestamp window ≤ 5 min, (d) full-body HMAC stored on `Transaction`, (e) per-source-IP rate limit (100/min). Any webhook failing the first two is rejected with 401; failing the timestamp or HMAC is logged and investigated.

---

## 13. Compliance — PIPL / GDPR

### 13.1 Retention Windows

| Data | Retention | Action After |
|---|---|---|
| `LoginGeoLog` | 12 months | Hard delete |
| `Transaction`, `Disbursement`, `AdminAuditLog` (financial actions) | 7 years (PRC tax law) | Hard delete |
| `Message` (chat content) | 24 months | Anonymize sender (`sender=NULL`, `sender_nickname='已注销'`) |
| `DisputeEvidence` | 3 years | Hard delete |
| `Order`, `Listing`, `Deposit` | Permanent (immutable for audit) | Preserved; user PII anonymized via §13.2 |
| `JWTRevocation` | Refresh lifetime + 30 days | Hard delete |
| `IdempotencyKey` | 24 hours | Hard delete (Celery Beat sweep) |
| `NotificationLog` | 12 months | Hard delete |

### 13.2 Data Subject Rights

- **Access / Portability (Art. 20):** `GET /api/v1/users/me/data-export/` returns a JSON document with the user's profile, orders, transactions, messages (anonymized where required by §13.1), audit-trail-relevant events. Download via signed URL, 24h TTL.
- **Erasure (Art. 17):** `DELETE /api/v1/users/me/` sets `User.is_anonymized=True`, nulls `User.phone`, and scrubs the linked `UserProfile` (`display_id`, `nickname`, `avatar_url`, `gender`, `real_name`, `id_card_number`, `id_verified_at`, `wechat_openid`, `wechat_unionid`) — triggering KMS re-encryption of the ID-card placeholder — and nulls actor FKs (`SET_NULL` policy). Ledger rows preserved per §13.1 retention. Real-name consent checkbox on `verify-identity` (Art. 7). (v3.4: PII fields relocated from `User` to `UserProfile`.)
- **Rectification (Art. 16):** standard profile update endpoints + `POST /users/me/verify-identity/` to correct ID card.
- **Withdraw consent:** same as erasure; re-onboarding requires a new phone.

### 13.3 Controller / Processor Roles

The platform is the controller for user PII. Alibaba Cloud (RDS, OSS, KMS) is a processor — DPA signed. No PII is shared with third parties except: (a) WeChat (OpenID via OAuth), (b) Alipay (real-name to Alipay for payment — opt-in), (c) CS (assigned orders only). All three are documented in the privacy policy at signup.

---

## 14. Testing Strategy (M-37)

| Layer | Tooling | Target | Scope |
|---|---|---|---|
| Unit | `pytest`, `pytest-django` | 80% coverage on service-layer logic | Pure logic |
| Integration | `pytest-django` + `pytest-asyncio` | All API endpoints, all WebSocket events | Full request/response cycle against test DB |
| Contract | `schemathesis` against drf-spectacular OpenAPI | 100% of endpoints | Fuzz-tests request shapes |
| Load | `locust` | 500 concurrent WS clients; 100 RPS payment webhooks | Per NFR-2 |
| Security | OWASP ZAP + `bandit` + `safety` | Per PR | Static + dynamic |
| Chaos | Custom script that toggles Redis/OSS/SMS off mid-flow | NFR-1 fallback paths | Verifies graceful degradation |
| CI matrix | GitHub Actions | Python 3.12 + 3.13; Django 6.0.x; SQLite + PostgreSQL | All PRs |

Test data: factory-boy with fixtures under `tests/fixtures/`. Game catalog bootstrap: `manage.py loaddata delta_force.json` (per-game fixtures — see §15.2).

---

## 15. Project Structure & Django App Layout (v3.4)

Codifies the Django project structure (per `NOTEs.md` conventions) and the Game ↔ ServiceType data model. The Phase-1/Phase-2 split is annotated inline; the authoritative Phase-1/Phase-2 scope table is §17.

### 15.1 Architectural Principles

1. **Games are data, not code.** Onboarding a game (CSGO, Overwatch) = a `Game` row + `GameServiceConfig` rows per service type (data migration / fixture). No per-game app. The configurable `attribute_schema` / `pricing_config` is the mechanism that makes this possible.
2. **Service types share a service-typed core.** `Listing`, `Order`, and `Payment` are shared entities discriminated by `service_type` — a rental listing and a trading listing are both rows in one `Listing` table, not separate models in separate apps. Service-specific **behavior** (pricing, order FSM, listing validation) and **extension models** (rental session, transfer record, companion booking) live in `apps/services/<service>/`.
3. **Layered architecture (§16).** Views = HTTP adapters; serializers = validation/translation; models = data schema; services = business logic; selectors = read queries. No business logic in views/serializers/models.
4. **One `admin.py` / `models.py` / `api/urls.py` per app**; settings split by environment (`config/settings/{base,dev,prod,test}.py`).
5. **Acyclic dependencies.** `common ← {all apps}`; `users ← {payments, listings, orders, chat, cs, platform}`; `catalog ← {listings, orders}`; `listings ← {orders}`; `orders` fans OUT to `{payments, chat, cs, platform}` (never receives). `chat` and `cs` deliberately have **no `signals.py`** — `orders` pushes system events explicitly to avoid an import cycle.

### 15.2 Game ↔ ServiceType Many-to-Many (Data Model)

`GameServiceConfig` **is** the M:N junction (one row per game×service-type offered, carrying that cell's config). `ServiceType` is a first-class lookup model. Everything game-specific nests under `Game` (reference data) or `GameServiceConfig` (cell config):

```
Game  (e.g. 三角洲行动)
 ├── GameItem          (FK→Game)                       — this game's equipment catalog
 ├── Skin              (FK→Game, rarity)               — this game's skins (→ 6-factor F5/F6)
 └── GameServiceConfig (FK→Game, FK→ServiceType,       — one row per (game, service_type) cell [M:N junction]
      │                 unique(game, service_type))
      ├── attribute_schema    (jsonschema Draft 2020-12 — listing shape for THIS cell)
      ├── pricing_config      (algorithm key + params: 6-factor base/penalty/cap,
      │                       daily_depreciation, deposit_bounds, beacon≥38, kd range…)
      ├── version             (FR-215)
      ├── CommissionConfig    (FK→GameServiceConfig)    — commission % for THIS cell
      └── OvertimeConfig      (FK→GameServiceConfig)    — overtime tiers for THIS cell (rental cells only)
```

**Models (`apps/catalog/models.py`):**
- `Game` — 三角洲行动 (P1), CSGO (P2), Overwatch (P2)  *[DATA — add via fixture]*
- `ServiceType` — `rental` (P1), `boosting` (P2), `companion`/陪玩 (P2), `account_trading`/账号买卖 (P2)
- `GameServiceConfig` — FK game, FK service_type, `unique(game, service_type)` + `attribute_schema` / `pricing_config` / `deposit_bounds` / `version`
- `GameItem` (FK→Game), `Skin` (FK→Game, rarity `standard`/`brick`/`red`)
- `CommissionConfig` (FK→GameServiceConfig), `OvertimeConfig` (FK→GameServiceConfig)

**Seed (scope matrix):**

|  | rental (P1) | boosting (P2) | 陪玩/companion (P2) | 账号买卖/account_trading (P2) |
|---|---|---|---|---|
| 三角洲行动 (P1) | ✅ Phase 1 (哈夫币 6-factor) | P2 | P2 | P2 |
| CSGO (P2) | P2 | P2 | P2 | P2 |
| Overwatch (P2) | P2 | P2 | P2 | P2 |

Per-game seed data lives in `apps/catalog/fixtures/<game_slug>.json` (Game + GameItems + Skins + GameServiceConfig + CommissionConfig + OvertimeConfig + pricing_config). Onboard a game = `manage.py loaddata <game_slug>.json`.

> **Design flag — `账号买卖` is not rental.** It is a permanent sale: no deposit-return, no rental timer, no overtime, no dispute window. It ships with its **own order lifecycle** (a `TradingOrderStrategy`, not the §10.3 rental FSM) in `apps/services/account_trading/`. The M:N + `GameServiceConfig` model supports this (each cell carries its own schema/flow config).

### 15.3 Directory Tree

```
project_root/                        # Backend only. Frontend (React H5, PC+mobile) is a separate project.
│
├── config/                          # Django project settings (NOTEs §1: split by environment)
│   ├── settings/{base.py, dev.py, prod.py, test.py}
│   ├── urls.py                      # ROOT_URLCONF: includes each app's api/urls.py under /api/v1/ + /admin/
│   ├── wsgi.py                      # Phase 1 runs WSGI (Gunicorn-ready, no container)
│   ├── asgi.py                      # (Phase 2) Channels ProtocolTypeRouter — inactive until chat/cs ship
│   ├── celery.py                    # single Celery app; @shared_task discovery
│   └── celery_beat.py               # centralized Beat schedule (timer sweeps, retention, heartbeats)
│
├── apps/
│   │   ╔══════════════════════════════════════════════════════════════════════════╗
│   │   ║  PHASE 1: users, catalog, listings, orders, payments,                   ║
│   │   ║          platform, dashboard, services/rental                           ║
│   │   ║  PHASE 2: chat, cs, services/account_trading, services/companion        ║
│   │   ║  GAMES = data (add via catalog, never an app). SERVICES M:N in catalog. ║
│   │   ╚══════════════════════════════════════════════════════════════════════════╝
│   │
│   ├── users/                       # ── P1 ── Identity & access; User aggregate + UserRole
│   │   ├── models.py                # User (UUID PK, balance DecimalField(12,2) CheckConstraint>=0),
│   │   │                            #   UserRole, JWTRevocation, IdempotencyKey, LoginGeoLog
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/auth/, /api/v1/users/
│   │   ├── services/                # AuthService, TokenService, UserService (KYC AES-256-GCM KMS),
│   │   │                            #   UserRoleService, IdempotencyService, LoginGeoService, WithdrawService
│   │   ├── selectors/user_selectors.py
│   │   ├── tasks.py                 # LoginGeoLog 12mo, JWTRevocation cleanup, IdempotencyKey 24h sweep
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── catalog/                     # ── P1 ── Games × ServiceTypes M:N + pricing config (DATA-driven)
│   │   ├── models.py                # Game, ServiceType, GameServiceConfig (M:N junction),
│   │   │                            #   GameItem, Skin, CommissionConfig, OvertimeConfig  (see §15.2)
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/games/, /api/v1/service-types/
│   │   ├── services/                # PricingService (6-factor), GameServiceConfigService (versioned
│   │   │                            #   schema + back-fill FR-214), CatalogCrudService, CommissionConfigService,
│   │   │                            #   OvertimeConfigService; pricing/ strategy registry (per-algorithm, shared)
│   │   ├── selectors/catalog_selectors.py
│   │   ├── fixtures/{delta_force.json, csgo.json, overwatch.json}   # per-game seed (P2 games deferred)
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── listings/                    # ── P1 ── SHARED Listing aggregate (service-typed, ONE table)
│   │   ├── models.py                # Listing (FK→GameServiceConfig pins game+service_type; service_type
│   │   │                            #   denormalized for filtering; account_hash [rental+trading only];
│   │   │                            #   attributes JSON validated vs config; status), FavoriteListing
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/listings/  (validation delegates to service strategy)
│   │   ├── services/                # ListingService (create/suspend/reactivate/archive FR-213),
│   │   │                            #   ListingReviewService (approve/reject), FavoriteService
│   │   ├── selectors/listing_selectors.py
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── orders/                      # ── P1 ── SHARED Order spine + base FSM dispatcher
│   │   ├── models.py                # Order (UUID PK, parties, listing, service_type, status, amounts,
│   │   │                            #   paid_at — GENERIC spine; rental anchors live in services/rental/RentalSession),
│   │   │                            #   OrderStatusEvent (append-only audit), ListingReservation (FR-413 double-lock),
│   │   │                            #   DisputeEvidence (SHA-256, 3yr — P1 manager-direct; cs [P2] layers on top)
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/orders/ — generic: create, list, detail, cancel,
│   │   │                            #   force-cancel (manager); service-specific actions routed via services/<service>/api/
│   │   ├── services/                # OrderService, order_fsm.py (base dispatcher → active service's strategy),
│   │   │                            #   AdminOrderService (FR-416), ListingReservationService, ReservationSweep,
│   │   │                            #   DisputeService (P1 manager-direct; P2 cs adds CSInvestigationService)
│   │   ├── selectors/order_selectors.py
│   │   ├── tasks.py                 # GENERIC timers: payment_timeout (15min), ListingReservation TTL sweep
│   │   ├── signals.py               # Order transition→Listing active/rented|sold (FR-414); paid→seller notification
│   │   │                            #   (P2: + paid→ChatRoom create FR-601)
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── payments/                    # ── P1 ── SHARED wallet-ledger money model + gateway escrow (§10.2/§10.4)
│   │   ├── models.py                # Transaction (HMAC webhooks, 7yr), Deposit, Disbursement (creator≠approver SoD),
│   │   │                            #   ManualDisbursementRequest (kill-switch FR-517)
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/payments/, /api/v1/wallet/  (refund-window cliff FR-515)
│   │   ├── services/                # PaymentCallbackService, WebhookSecurityService (§11.6), GatewayRouter,
│   │   │                            #   DisbursementService, WalletService (atomic UPDATE…WHERE balance>=0),
│   │   │                            #   RefundService, DepositService, OvertimeService (reads catalog.OvertimeConfig),
│   │   │                            #   ManualDisbursementRequestService
│   │   ├── selectors/{payment,disbursement}_selectors.py
│   │   ├── tasks.py                 # webhook retry backoff, dispute_window_end Disbursement auto-create, T-1h CS-hold notify
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── platform/                    # ── P1 ── Cross-cutting infra: audit, notifications, flags, idempotency
│   │   ├── models.py                # AdminAuditLog (immutable, PROTECT, 7yr), IdempotencyKey (24h, CASCADE),
│   │   │                            #   NotificationLog (12mo), FeatureFlag (Redis-cached §11.5)
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/platform/  (flag reads; no business writes)
│   │   ├── services/                # AuditService, IdempotencyService, NotificationService (Celery-only FR-1108),
│   │   │                            #   BrowserPushService, WeChatTemplateService, SMSService, ChatboxFallbackService
│   │   │                            #   (P2: chatbox fallback becomes real; P1: notifications cover system messages),
│   │   │                            #   FeatureFlagService, RetentionService (§13.1), ManagerBootstrapService (FR-1201)
│   │   ├── selectors/platform_selectors.py
│   │   ├── tasks.py                 # NotificationLog 12mo, IdempotencyKey 24h, JWTRevocation, AdminAuditLog 7yr, cache warm
│   │   └── admin.py  tests/  migrations/
│   │
│   ├── dashboard/                   # ── P1 ── Manager-facing admin dashboard APIs (NOTEs #8/#9)
│   │   ├── api/{serializers,views,urls,validators}.py   # /api/v1/dashboard/  (IsManager)
│   │   ├── services/                # DashboardAnalyticsService (FR-1209), ManagerOrderService,
│   │   │                            #   ManagerListingService, ManagerDisbursementService (delegate to owning apps)
│   │   └── selectors/dashboard_selectors.py
│   │       # no models.py — aggregated reads across apps (NOTEs #9). (P2: + CS-overview view)
│   │
│   ├── services/                    # PER-SERVICE behavior + service-specific extension models (strategies)
│   │   ├── registry.py              # service_type → {order_fsm, pricing, listing_schema} strategy registry
│   │   ├── rental/                  # ── P1 ── rental (三角洲行动 × rental)
│   │   │   ├── models.py            # RentalSession (1:1 Order: ALL §10.1 rental anchors — deposit_amount,
│   │   │   │                        #   seller_ack_deadline_at, login_deadline_at, login_confirmed_at, login_pushed_at,
│   │   │   │                        #   asset_verification_ends_at, expires_at, grace_expires_at, dispute_window_ends_at, overtime)
│   │   │   ├── strategies.py        # RentalOrderStrategy (§10.3 FSM), RentalPricingStrategy (6-factor 哈夫币)
│   │   │   ├── api/{serializers,views,urls}.py   # rental order actions under /api/v1/orders/: acknowledge,
│   │   │   │                        #   confirm-login, report-asset-mismatch, report-damage, confirm-no-damage, call-seller
│   │   │   ├── tasks.py             # RENTAL timers: seller_ack_deadline, login_deadline, asset_verification_end,
│   │   │   │                        #   rental_expiry, dispute_window_end, login_pushed_stuck +24h
│   │   │   └── apps.py admin.py tests/ migrations/
│   │   ├── account_trading/         # ══ P2 ══ 账号买卖 — permanent sale (own FSM, NOT rental)
│   │   │   ├── models.py            # TradingTransfer (1:1 Order: sale_price, handover/transfer status)
│   │   │   ├── strategies.py        # TradingOrderStrategy (sale FSM; NO deposit-return/timer/dispute), TradingPricingStrategy
│   │   │   └── api/ tasks.py apps.py admin.py tests/ migrations/
│   │   └── companion/               # ══ P2 ══ 陪玩 — hire a player (own FSM, no account transfer)
│   │       ├── models.py            # CompanionProfile, BookingSlot, CompanionBooking (1:1 Order)
│   │       ├── strategies.py        # CompanionOrderStrategy (booking FSM), CompanionPricingStrategy (hourly)
│   │       └── api/ tasks.py apps.py admin.py tests/ migrations/
│   │
│   ├── chat/                        # ══ PHASE 2 ══ Real-time chatbox; Channels consumer (with cs)
│   │   ├── models.py                # ChatRoom (1:1 paid Order), ChatParticipant (left_at), Message (sequence_no per-room PK)
│   │   ├── api/  services/  selectors/  tasks.py  consumers.py  admin.py  tests/  migrations/
│   │   # no signals.py — orders pushes system events explicitly (avoid orders<->chat cycle)
│   │
│   └── cs/                          # ══ PHASE 2 ══ CS-agent ops (§3.3); online tracking + assignment + tickets
│       ├── models.py                # CSAssignmentHistory, CSAssignmentPermission, Ticket
│       │                            #   [DisputeEvidence stays in orders — cs reads it]
│       ├── api/  services/  selectors/  tasks.py  consumers.py  admin.py  tests/  migrations/
│
├── common/                          # shared utilities (NOTEs lines 47-55)
│   ├── utils/{pagination.py, exceptions.py, mixins.py, helpers.py}
│   ├── middleware/{request_id.py, rate_limit.py}
│   ├── permissions/{base.py, roles.py, scoped.py}     # IsAuthenticated/IsOwner; IsCS(P2)/IsManager; IsSellerOfListing/IsBuyerOfOrder
│   ├── validators/{attribute_schema.py, phone.py, id_card.py, deposit_bounds.py, file_security.py}
│   └── channels/jwt_auth_middleware.py                 # (Phase 2) first-message JWT handshake for WS (§7.1)
│
├── scripts/{load_test_data.py, cleanup.py, bootstrap_manager.py}   # bootstrap_manager: 2nd-manager SoD (FR-1201/M-34)
├── requirements/{base.txt, dev.txt, prod.txt, test.txt}            # NO Dockerfile / docker-compose by design
├── manage.py
└── README.md
```

### 15.4 App Responsibilities (summary)

| App | Phase | Responsibility | Key models |
|---|---|---|---|
| users | P1 | Identity, auth, JWT, KYC, wallet balance, withdraw | User, UserRole, JWTRevocation, IdempotencyKey, LoginGeoLog |
| catalog | P1 | Games × ServiceTypes M:N, pricing config, reference data | Game, ServiceType, GameServiceConfig, GameItem, Skin, CommissionConfig, OvertimeConfig |
| listings | P1 | Shared Listing aggregate (service-typed) + favorites | Listing, FavoriteListing |
| orders | P1 | Shared Order spine + base FSM dispatcher + listing lock + evidence | Order, OrderStatusEvent, ListingReservation, DisputeEvidence |
| payments | P1 | Wallet-ledger money model + gateway escrow | Transaction, Deposit, Disbursement, ManualDisbursementRequest |
| platform | P1 | Cross-cutting: audit, notifications, flags, idempotency, retention | AdminAuditLog, IdempotencyKey, NotificationLog, FeatureFlag |
| dashboard | P1 | Manager dashboard APIs (aggregated, IsManager) | *(no models)* |
| services/rental | P1 | Rental FSM + 6-factor pricing + rental session | RentalSession |
| services/account_trading | P2 | Sale FSM + transfer record | TradingTransfer |
| services/companion | P2 | Booking FSM + player profile/schedule | CompanionProfile, BookingSlot, CompanionBooking |
| chat | P2 | Real-time chatbox (Channels) | ChatRoom, ChatParticipant, Message |
| cs | P2 | CS online status + assignment + tickets | CSAssignmentHistory, CSAssignmentPermission, Ticket |

### 15.5 Migration Order & How to Grow

**Migration order (Phase 1):** `users → catalog → listings → orders → payments → platform → dashboard → services/rental`. Phase 2 adds: `services/account_trading → services/companion → chat → cs`.

| You add… | What you do | New app? |
|---|---|---|
| A game (CSGO, Overwatch) | `Game` row + `GameServiceConfig` rows per service type (data fixture) | ❌ no code |
| A service type (账号买卖, 陪玩) | new `apps/services/<service>/` package (strategies + extension model) + register in `services/registry.py` + `ServiceType` row | ✅ one slice only — Listing/Order/Payment stay shared |
| A new (game, service) cell | one `GameServiceConfig` row | ❌ no code |
| A novel pricing algorithm (not expressible as `pricing_config` params) | add a strategy class to `apps/catalog/services/pricing/` keyed by `pricing_config.algorithm` (shared across games) | ❌ shared, not per-game |



---


## 17. Phase-1 / Phase-2 Scope Split (v3.4)

The real-time chatbox and CS-agent layer are deferred to Phase 2 (technical details to be finalized). The order lifecycle has REST endpoints that do not depend on them, so Phase 1 runs **REST + Celery + manager-direct** with no WebSocket.

### 17.1 Phase 2 (deferred)

| Deferred | FR / section | Why |
|---|---|---|
| Real-time chatbox | FR-600 (FR-601–615), §7 chat events | Channels/WebSocket technical design TBD |
| Login-push QR relay | FR-702/703 (buyer uploads QR, seller scans) | Ships with chatbox (Phase 2); Phase 1 login is out-of-band + REST `confirm-login` (§17.3) |
| CS-agent system | FR-1000 (FR-1001–1011), §3.3 | CS assignment/online-status design TBD |
| Django Channels / WebSocket | §1.1, §7, `config/asgi.py`, `common/channels/` | Ships with chat/cs |
| Face ID | §9, §6.4 `face_verified` | Megvii integration deferred; filter inert |
| Multi-game onboarding | §9, §15.2 | CSGO/Overwatch = Phase-2 data operation |
| Non-rental service types | §9, §15.3 `services/account_trading`, `services/companion` | 陪玩 / 账号买卖 (own FSMs) |
| Mid-session rental extension | §9 | — |
| Multi-attribute geo-distance search | §9 | — |
| Mobile admin app | §9 | REST bridge in §6.13 (P1); UI P1/P2 |

### 17.2 Phase 1 substitutes (no chat/CS)

| Flow | Phase-1 mechanism |
|---|---|
| Login confirm (FR-704) | REST `POST /orders/{id}/confirm-login/` (both parties) |
| Asset verification (FR-750) | REST `POST /orders/{id}/report-asset-mismatch/` + 10-min Celery timer → **manager** review → Disbursement |
| Disputes (FR-900) | REST `POST /orders/{id}/report-damage/` + evidence via signed-URL (§6.11) → **manager** decides in Django Admin → Disbursement |
| System messages (FR-605) | **Notifications** (browser push / WeChat SA / SMS, FR-1100) — not chatbox |
| "Call Seller" (FR-612) | REST `POST /orders/{id}/call-seller/` → push notification |
| CS escalations in §10.3 | **Manager notification** (browser push + SMS) + manager acts in Django Admin. No CS pool, no round-robin. |
| Seller/buyer no-show (FR-405a/407) | Timers fire as-is; `login_pushed_stuck` → manager alert → auto-cancel at +24h |
| Disbursement approval (FR-310/§10.2) | Unchanged — manager approves |

### 17.3 Login-push QR exchange — cancelled at Phase 1

**Decision (v3.4a):** the platform-mediated login-push QR is **cancelled for Phase 1**. The QR-mediated flow — buyer uploads a game login QR (FR-702) and seller scans it in-app (FR-703) — ships in **Phase 2 with the chatbox** (the chatbox is where the QR was shared).

**Phase 1 login flow:** login coordination is **out-of-band** — buyer and seller exchange the game login QR via WeChat/phone externally; the platform does not store or relay the QR. The platform records the outcome only: both parties confirm login via REST `POST /api/v1/orders/{id}/confirm-login/` (FR-704), after which the order transitions per §10.3. The 1-hour login window (FR-405/406/407), seller Acknowledge (FR-405a), and no-show handling are unchanged.

> Rationale: the QR relay was the last chatbox-dependent piece of the rental flow; deferring it (rather than building a Phase-1 QR-upload substitute) keeps Phase 1 purely REST + notifications. The seller still Acknowledges and both parties still confirm-login server-side, so the order state machine and all timing anchors are unaffected.

### 17.4 Phase-1 dispute / evidence handling

`DisputeEvidence` (SHA-256-hashed screenshots, 3yr retention) lives in `orders` (not `cs`) so Phase-1 disputes work without the CS app. Phase-1 flow: seller/buyer reports damage via REST → uploads evidence via signed-URL → **manager** reviews in Django Admin → creates one or more `Disbursement` records (FR-906/907) → approves per §10.2. The `cs` app (Phase 2) adds `CSInvestigationService` and the CS-agent assignment layer on top of the same `DisputeEvidence` rows — no model migration needed when CS ships.

### 17.5 State-machine references (Phase-1 vs Phase-2)

Wherever the §10.3 canonical transitions reference "CS escalation alert" or "default Admin fallback" (e.g., `login_pushed → login_pushed_stuck`, `asset_verification → disputed`, no-show paths), **Phase 1 substitutes a manager notification** (browser push + SMS) and manager action in Django Admin. The `disputed` state's resolver is the **manager** in Phase 1; in Phase 2 it becomes CS-investigation-then-manager. The transitions themselves are unchanged — only the human actor and notification channel differ. The ROLE-6 coverage gap (original idea: CS confirms login status) is thereby absorbed: Phase 1 has no CS login-confirmation gate by design (dual self-confirm + manager fallback); the CS gate becomes a Phase-2 enhancement.
