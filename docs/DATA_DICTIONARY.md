# Data Dictionary

Technical reference for every model and field in the codebase.  
For domain terminology and naming conventions, see [GLOSSARY.md](file:///Users/levi/Desktop/account-renting/GLOSSARY.md).

---

## Common — Abstract Base Models

### `TimeStampedModel` *(abstract)*

Source: [common/models.py](file:///Users/levi/Desktop/account-renting/common/models.py#L6-L17)

All domain models inherit these timestamp fields.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `created_at` | `DateTimeField` | `auto_now_add=True` | Set once on creation |
| `updated_at` | `DateTimeField` | `auto_now=True` | Updated on every save |

---

### `LifecycleModel` *(abstract, extends TimeStampedModel)*

Source: [common/models.py](file:///Users/levi/Desktop/account-renting/common/models.py#L20-L29)

Base for entities that follow a status-machine lifecycle (Listing, Order, Payment, Disbursement).

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `status` | `CharField(32)` | `db_index` | Overridden with model-specific choices |

---

## Catalog Context

### `Game` *(extends TimeStampedModel)*

Source: [apps/catalog/models.py](file:///Users/levi/Desktop/account-renting/apps/catalog/models.py#L8-L20)

A playable title in the marketplace catalog.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `slug` | `SlugField(64)` | `unique` | URL-safe identifier |
| `name` | `CharField(128)` | required | Display name (e.g. 三角洲行动) |
| `is_active` | `BooleanField` | `default=True` | Soft-delete / visibility toggle |
| `attributes` | `JSONField` | `default=dict, blank` | Extensible metadata bag |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Ordering:** `name` ASC

---

### `ServiceType` *(extends TimeStampedModel)*

Source: [apps/catalog/models.py](file:///Users/levi/Desktop/account-renting/apps/catalog/models.py#L23-L35)

Kind of marketplace offering (e.g. `account_rental`).

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `code` | `SlugField(64)` | `unique` | Machine-readable identifier |
| `name` | `CharField(128)` | required | Human-readable label |
| `is_active` | `BooleanField` | `default=True` | Soft-delete / visibility toggle |
| `attributes` | `JSONField` | `default=dict, blank` | Extensible metadata bag |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Ordering:** `code` ASC

---

### `Offering` *(extends TimeStampedModel)*

Source: [apps/catalog/models.py](file:///Users/levi/Desktop/account-renting/apps/catalog/models.py#L38-L61)

Junction pairing a Game with a ServiceType — declares which services a game exposes.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `game` | `FK → Game` | `PROTECT`, related: `offerings` | Parent game |
| `service_type` | `FK → ServiceType` | `PROTECT`, related: `offerings` | Parent service type |
| `is_active` | `BooleanField` | `default=True` | Soft-delete / visibility toggle |
| `notes` | `CharField(255)` | `blank` | Internal notes |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Constraints:**
- `UNIQUE(game, service_type)` — one offering per game–service pair

**Ordering:** `game__name` ASC, `service_type__code` ASC

---

## Listings Context

### `Listing` *(extends LifecycleModel)*

Source: [apps/listings/models.py](file:///Users/levi/Desktop/account-renting/apps/listings/models.py#L12-L55)

A seller's published rental offer under one Offering.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `seller` | `FK → User` | `PROTECT`, related: `listings` | The user publishing this listing |
| `offering` | `FK → Offering` | `PROTECT`, related: `listings` | Which game + service type |
| `title` | `CharField(200)` | required | Listing headline |
| `description` | `TextField` | `blank` | Detailed description |
| `rent` | `DecimalField(10,2)` | `min=0.01` | Rental fee (¥) |
| `deposit` | `DecimalField(10,2)` | `min=0.00` | Security deposit (¥) |
| `rental_days` | `PositiveIntegerField` | `min=1` | Duration of the rental |
| `status` | `CharField(32)` | `db_index`, default: `pending_review` | Lifecycle status |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Status choices:**

| Value | Label |
|:------|:------|
| `pending_review` | Pending review |
| `active` | Active |
| `rented` | Rented |
| `rejected` | Rejected |
| `archived` | Archived |

**Ordering:** `created_at` DESC

---

## Orders Context

### `Order` *(extends LifecycleModel)*

Source: [apps/orders/models.py](file:///Users/levi/Desktop/account-renting/apps/orders/models.py)

A buyer's rental agreement for one Listing. Financial fields are **snapshots** captured at order-placement time.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `listing` | `FK → Listing` | `PROTECT`, related: `orders` | The rented listing |
| `buyer` | `FK → User` | `PROTECT`, related: `orders_as_buyer` | User placing the order |
| `seller` | `FK → User` | `PROTECT`, related: `orders_as_seller` | Denormalised from listing for query speed |
| `rent` | `DecimalField(10,2)` | `min=0.01` | **Snapshot** of listing rent at placement |
| `deposit` | `DecimalField(10,2)` | `min=0.00` | **Snapshot** of listing deposit at placement |
| `rental_days` | `PositiveIntegerField` | `min=1` | **Snapshot** of listing rental days |
| `commission_rate` | `DecimalField(5,4)` | snapshot | Offering commission rate at placement |
| `commission_amount` | `DecimalField(10,2)` | snapshot | `rent × commission_rate` |
| `handling_fee_rate` | `DecimalField(5,4)` | snapshot | Offering handling fee rate at placement |
| `handling_fee_amount` | `DecimalField(10,2)` | snapshot | `rent × handling_fee_rate` |
| `status` | `CharField(32)` | `db_index`, default: `pending` | Lifecycle status |
| `paid_at` | `DateTimeField` | `null, blank` | Timestamp when payment succeeded |
| `ends_at` | `DateTimeField` | `null, blank` | Computed: `paid_at + rental_days` |
| `seller_acked_at` | `DateTimeField` | `null, blank` | Seller acknowledge timestamp |
| `buyer_confirmed_at` | `DateTimeField` | `null, blank` | Buyer confirmed account login |
| `seller_confirmed_at` | `DateTimeField` | `null, blank` | Seller confirmed account login |
| `asset_verification_started_at` | `DateTimeField` | `null, blank` | Dual-confirm → verification window |
| `login_deadline_at` | `DateTimeField` | `null, blank` | `paid_at + 1h` |
| `force_cancel_reason` | `CharField(32)` | blank, choices | Manager/system cancel reason |
| `refunded_at` | `DateTimeField` | `null, blank` | When order entered `refunded` |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Status choices:**

| Value | Label |
|:------|:------|
| `pending` | Pending |
| `paid` | Paid |
| `login_pushed` | Login pushed |
| `asset_verification` | Asset verification |
| `active_rental` | Active rental |
| `completed` | Completed |
| `cancelled` | Cancelled |
| `refunded` | Refunded |

**Computed properties:**
- `is_login_stuck` — `status == login_pushed` and `now > login_deadline_at` (not a persisted status)

**Key transitions:**
- `mark_as_paid()` — `pending → paid`, sets `paid_at`, `ends_at`, `login_deadline_at`
- `acknowledge_seller(actor)` — `paid → login_pushed` (seller only)
- `confirm_login(actor)` — on `login_pushed`; dual confirm → `asset_verification`
- `start_rental()` — `asset_verification → active_rental` (timer or Manager)
- `report_asset_mismatch(actor)` — `asset_verification → cancelled` + `force_cancel_reason=seller_fault`
- `complete()` — `paid|active_rental → completed` when `ends_at ≤ now`
- `cancel(actor)` — buyer cancels `pending → cancelled` (releases reservation)
- `force_cancel(reason)` — manager/system cancel from post-payment states with money-path reason
- `mark_refunded()` — `completed|cancelled → refunded` after buyer-bound disbursements execute

**Ordering:** `created_at` DESC

### `LoginQrAsset` *(extends TimeStampedModel)*

Order-scoped QR image. Fields: `order` (FK PROTECT), `image` (FileField), `uploaded_by`, `is_active`. Only one active per order.

### `ListingReservation` *(extends TimeStampedModel)*

15-minute exclusive hold on a listing at order placement. Fields: `listing`, `buyer`, `expires_at`. Released on pay or cancel; expired rows swept by Celery / check-on-read (cancels pending order).

---

## Payments & outbound disbursement Context

### `Payment` *(extends LifecycleModel)*

Source: [apps/payments/models.py](file:///Users/levi/Desktop/account-renting/apps/payments/models.py#L11-L51)

An inbound payment attempt tied to an Order.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `order` | `FK → Order` | `PROTECT`, related: `payments` | The order being paid for |
| `provider` | `CharField(32)` | `db_index` | Payment provider (`fake`, `alipay`, `wechat`) |
| `amount` | `DecimalField(12,2)` | required | Total amount charged |
| `currency` | `CharField(8)` | `default="CNY"` | ISO currency code |
| `status` | `CharField(32)` | `db_index`, default: `created` | Lifecycle status |
| `external_id` | `CharField(128)` | `blank, db_index` | Provider's transaction reference |
| `client_payload` | `JSONField` | `default=dict, blank` | Raw provider callback data |
| `succeeded_at` | `DateTimeField` | `null, blank` | Timestamp of successful payment |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Status choices:**

| Value | Label |
|:------|:------|
| `created` | Created |
| `succeeded` | Succeeded |
| `failed` | Failed |

**Computed properties:**
- `pay_total` — returns `amount`

**Constraints:**
- `UNIQUE(provider, external_id)` WHERE `external_id != ""` — prevents duplicate provider callbacks

**Ordering:** `created_at` DESC

---

### `Disbursement` *(extends LifecycleModel)*

Source: [apps/payments/models.py](file:///Users/levi/Desktop/account-renting/apps/payments/models.py#L54-L121)

A money-out intent that requires Manager approval before execution.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `order` | `FK → Order` | `PROTECT`, related: `disbursements` | Source order |
| `payment` | `FK → Payment` | `PROTECT, null, blank`, related: `disbursements` | Originating payment (optional) |
| `user` | `FK → User` | `PROTECT`, related: `disbursements` | Recipient (buyer for refunds, seller for payout) |
| `type` | `CharField(32)` | `db_index` | Disbursement category |
| `amount` | `DecimalField(12,2)` | `CHECK(amount > 0)` | Disbursement amount |
| `currency` | `CharField(8)` | `default="CNY"` | ISO currency code |
| `status` | `CharField(32)` | `db_index`, default: `pending_approval` | Approval lifecycle |
| `notes` | `CharField(255)` | `blank` | Internal notes |
| `rejection_reason` | `CharField(255)` | `blank` | Reason if rejected by Manager |
| `external_refund_id` | `CharField(128)` | `blank` | Provider's refund reference |
| `approved_at` | `DateTimeField` | `null, blank` | When Manager approved |
| `executed_at` | `DateTimeField` | `null, blank` | When funds were transferred |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Type choices:**

| Value | Label |
|:------|:------|
| `deposit_refund` | Deposit refund |
| `seller_payout` | Seller payout |
| `full_refund` | Full refund (rent + deposit) |

**Status choices:**

| Value | Label |
|:------|:------|
| `pending_approval` | Pending approval |
| `approved` | Approved |
| `executed` | Executed |
| `failed` | Failed |
| `rejected` | Rejected |

**Constraints:**
- `CHECK(amount > 0)` — amount must be positive
- `UNIQUE(order, type)` — one disbursement per type per order

**Indexes:**
- Composite `(status, type)`

**Ordering:** `created_at` DESC

---

## Users Context

### `UserProfile` *(extends TimeStampedModel)*

Source: [apps/users/models.py](file:///Users/levi/Desktop/account-renting/apps/users/models.py#L11-L34)

1:1 extension of `auth.User` for platform-specific data.

| Field | Type | Constraints | Description |
|:------|:-----|:------------|:------------|
| `user` | `OneToOne → User` | `CASCADE`, related: `profile` | Django auth user |
| `balance` | `DecimalField(12,2)` | `default=0.00, CHECK(≥ 0)` | Wallet balance for seller payouts |
| `created_at` | | | *inherited* |
| `updated_at` | | | *inherited* |

**Constraints:**
- `CHECK(balance >= 0)` — balance cannot go negative

---

## Entity–Relationship Summary

```
User 1──1 UserProfile
  │
  ├──< Listing (as seller)
  ├──< Order (as buyer)
  ├──< Order (as seller)
  └──< Disbursement (as recipient)

Game >──< ServiceType  (via Offering junction)
            │
         Offering
            │
         Listing
            │
         Order
          ├──< Payment
          └──< Disbursement
```
