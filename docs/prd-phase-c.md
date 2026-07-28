# PRD — Phase C: Core Rental Lifecycle

| Field | Detail |
|---|---|
| Version | 1.0 |
| Date | 2026-07-29 |
| Status | **Ready for agent** |
| Builds on | [prd-phase-a.md](./prd-phase-a.md), [prd-phase-b.md](./prd-phase-b.md), Phase A + B code |
| Glossary | [CONTEXT.md](../CONTEXT.md) |
| Decisions | [docs/adr/](./adr/) (0009–0011 to be created) |
| Explicitly not | [backend.md](../backend.md), [backend-phase1.md](../backend-phase1.md) — reference only; this file wins for Phase C |

---

## Problem Statement

Phase A proved the rental shape with a 5-state toy FSM and simulated money. Phase B added real payment architecture (gateway abstraction, disbursements, wallet). But the **rental lifecycle itself** is still a stub — there's no seller acknowledgement step, no login QR relay, no asset verification window, no auto-confirm for unresponsive parties, no honest `refunded` terminal state, and no pricing structure (commission, handling fee, deposit bounds). The platform cannot run a real rental end-to-end.

A buyer who pays today goes straight to "dual confirm login" with no QR relay mechanism, no verification window, and no timeout protection. A manager who force-cancels has no way to record *why* or route money differently for buyer-fault vs seller-fault. The order says "cancelled" even after refunds are executed — dishonest status.

## Solution

Expand the Order FSM from 5 toy states to 8 production states, completing the rental lifecycle from payment through refund. Add platform pricing structure (commission, handling fee, deposit bounds) with per-offering configurable rates invisible to users. Add Celery-based active timers for deadlines that must fire proactively (seller ack, auto-confirm, asset verification). Add a force-cancel reason enum with fixed money paths. Add the `refunded` terminal state that only appears after buyer money is actually returned.

---

## User Stories

1. As a Seller, I want to set a deposit within bounds [1×, 5×] of rent, so that the deposit is proportional to the rental value
2. As a Buyer, I want to see my total payment (rent + handling fee + deposit) when placing an order, so that I know exactly what I'm paying
3. As a Buyer, I want the commission and handling fee rates to be invisible to me, so that I'm not confused by platform internals
4. As a Seller, I want the commission rate to be invisible to me, so that I just see my net payout
5. As a Manager, I want to configure commission and handling fee rates per game offering, so that different games can have different economics
6. As a Seller, I want to acknowledge an order after the buyer pays, so that the platform knows I'm ready to proceed with the login
7. As a Buyer, I want the order to auto-cancel with a full refund if the seller doesn't acknowledge within 30 minutes, so that I'm not stuck waiting
8. As a Buyer, I want to upload a login QR code image after the seller acknowledges, so that the seller can scan it to log into the game
9. As a Seller, I want to view the buyer's uploaded QR code on the order detail, so that I can scan it and log in
10. As a Buyer, I want to replace the QR code if I uploaded the wrong one, so that the seller always has the correct one
11. As a Buyer, I want to confirm login after the seller has logged in, so that the platform knows the login worked
12. As a Seller, I want to confirm login after I've logged in, so that the platform knows I've accessed the account
13. As a Buyer, I want the system to auto-confirm the silent party after 15 minutes, so that the rental isn't blocked by an unresponsive party
14. As a Buyer, I want a 10-minute asset verification window after login is confirmed, so that I can check the account before the rental starts
15. As a Buyer, I want to report an asset mismatch during verification, so that I can get a full refund if the account isn't as described
16. As a Buyer, I want the rental to start automatically after the 10-minute verification window, so that I don't have to wait for manual approval
17. As a Buyer, I want the rental to complete when the rental period ends, so that the deposit is returned
18. As a Buyer, I want the order to show "refunded" only after my money is actually back, so that the status is honest
19. As a Seller, I want to receive my payout (rent net commission) after the rental completes, so that I'm compensated for the rental
20. As a Manager, I want to force-cancel an order with a specific reason, so that the money path is deterministic
21. As a Manager, I want force-cancel reason "buyer_fault" to pay the seller (rent net commission + deposit), so that the seller is compensated for buyer abuse
22. As a Manager, I want force-cancel reason "seller_fault" to fully refund the buyer, so that the buyer is protected from seller misconduct
23. As a Manager, I want force-cancel reason "mutual_agree" to fully refund the buyer, so that consensual cancellations are handled cleanly
24. As a Manager, I want force-cancel reason "platform_error" to fully refund the buyer, so that bugs don't harm users
25. As a Manager, I want force-cancel reason "safety_fraud" to fully refund the buyer and flag both parties, so that fraud is handled safely
26. As a Manager, I want force-cancel reason "other" to be rejected, so that money paths are never ambiguous
27. As a Buyer, I want a 15-minute reservation when I place an order, so that the listing is held for me while I pay
28. As a Buyer, I want to be limited to 2 active orders, so that I can't hoard rentals
29. As a Buyer, I want to be limited to 1 pending order, so that I can't spam pending orders
30. As a Seller, I want the order to show "login_pushed" after I acknowledge, so that I know the buyer needs to upload the QR
31. As a Seller, I want the order to show "asset_verification" after both parties confirm login, so that I know the buyer is checking the account
32. As a Seller, I want the order to show "active_rental" after verification passes, so that I know the rental is in progress
33. As a Buyer, I want the order to show "refunded" after all my refunds are processed, so that I know the money is back
34. As a Manager, I want the order status to show "refunded" instead of "cancelled" after refunds are executed, so that the status reflects reality
35. As a Manager, I want active timers to fire proactively via Celery, so that deadlines are enforced even when nobody is reading the order
36. As a Developer, I want passive transitions (complete, dispute window) to remain check-on-read, so that I don't add unnecessary Celery overhead

---

## Implementation Decisions

### Pricing structure

- **Commission and handling fee rates** live on the `Offering` model as typed `DecimalField`s (`commission_rate`, `handling_fee_rate`), default 5% each. Admin-configurable per game × service type. Invisible to buyers and sellers (rates not exposed in API responses; only amounts where relevant).
- **Order snapshots**: `place_order` snapshots `commission_rate`, `commission_amount`, `handling_fee_rate`, `handling_fee_amount` onto the Order at creation time (same pattern as existing `rent`/`deposit` snapshots from Listing). This ensures money paths are deterministic even if rates change later.
- **Pay total** = `rent + handling_fee_amount + deposit` (was: `rent + deposit`). Payment creation amount updated accordingly.
- **Deposit bounds**: `create_listing` rejects `deposit < rent` or `deposit > 5 × rent`. Validation in the listing service layer.
- **Seller payout** on completion = `rent × (1 − commission_rate)` (was: `rent`).
- **Full refund** amount = `rent + handling_fee_amount + deposit` (was: `rent + deposit`).

### Order FSM expansion

The Order status enum expands from 5 to 8 states:

```
pending → paid → login_pushed → asset_verification → active_rental → completed → refunded
                                                                                     ↗
                              cancelled → refunded (after buyer disbursements executed)
```

- `active` is **renamed** to `active_rental` via data migration. Existing orders in `active` are migrated to `active_rental`.
- **`login_pushed`**: entered when seller acknowledges after payment. Seller ack is a new action (`acknowledge_seller`) available on `paid` orders. Sets `seller_acked_at`.
- **`asset_verification`**: entered when both parties confirm login (dual confirm). Sets `asset_verification_started_at`. 10-minute window where buyer can report mismatch.
- **`active_rental`**: entered from `asset_verification` after 10-minute timer expires with no mismatch report (or Manager manual approval). Rental is in progress.
- **`refunded`**: terminal state. Entered from `completed` or `cancelled` after all buyer-bound disbursements are `EXECUTED`. Sets `refunded_at`.

**Revised transitions:**
- `mark_as_paid()`: idempotent check includes `ACTIVE_RENTAL`. Sets `login_deadline_at = paid_at + 1h`.
- `confirm_login()`: entry condition changes from `PAID` to `LOGIN_PUSHED`. On dual confirm, transitions to `ASSET_VERIFICATION` (was: `ACTIVE`).
- `complete()`: filters on `ACTIVE_RENTAL` (was: `ACTIVE`). Also allows `PAID` for Phase A compat edge case.
- `force_cancel(reason)`: adds `reason` parameter, validates against enum, stores `force_cancel_reason`, passes reason through signal. Valid from any non-terminal state.
- New: `acknowledge_seller(actor)` — paid → login_pushed. Seller only.
- New: `start_rental()` — asset_verification → active_rental. System (timer) or Manager.
- New: `report_asset_mismatch(actor)` — asset_verification → cancelled. Buyer only. Triggers full refund disbursements.
- New: `mark_refunded()` — completed/cancelled → refunded. System only (triggered by disbursement execution signal).

**`login_pushed_stuck`** is NOT a persisted status. It's a computed property: `is_login_stuck = status == LOGIN_PUSHED and now > login_deadline_at`. The free-cancel check uses this condition, not a separate status.

### New Order fields

- `seller_acked_at` — DateTimeField, null
- `asset_verification_started_at` — DateTimeField, null
- `login_deadline_at` — DateTimeField, null (set at `paid_at + 1h`)
- `force_cancel_reason` — CharField, choices from reason enum, blank
- `refunded_at` — DateTimeField, null
- `commission_rate` — DecimalField, snapshotted from Offering
- `commission_amount` — DecimalField, calculated at order time
- `handling_fee_rate` — DecimalField, snapshotted from Offering
- `handling_fee_amount` — DecimalField, calculated at order time

### LoginQrAsset

- New model: order-scoped QR image. Fields: `order` (FK, PROTECT), `image` (FileField), `uploaded_by` (FK → User), `is_active` (Boolean). Inherits `TimeStampedModel`.
- **Backend-mediated upload**: `POST /orders/{id}/login-qr/` — multipart, buyer only, order must be `login_pushed`. Validates magic bytes + MIME (image/*) + size (≤ 5MB).
- **Replace**: uploading a new QR deactivates the old one (`is_active = False`) and creates a new one. Only one active QR per order.
- **Read**: seller and buyer see the active QR URL in the order detail serializer.
- No signed URLs in Phase C (deferred to production hardening). Local file storage for dev; OSS for prod is a settings switch.

### Force-cancel reason enum

Six reason codes with fixed money paths:

| Reason | Money path | Disbursement type |
|---|---|---|
| `buyer_fault` | Rent net commission + deposit → seller wallet | `cancellation_payout_to_seller` |
| `seller_fault` | Rent + handling fee + deposit → buyer (gateway refund) | `full_refund` |
| `mutual_agree` | Same as seller_fault | `full_refund` |
| `platform_error` | Same as seller_fault | `full_refund` |
| `safety_fraud` | Same as seller_fault + flag both parties | `full_refund` |
| `other` | Rejected with 422-equivalent error | N/A |

- `force_cancel(reason)` validates reason ∈ enum before transitioning. `other` raises `OrderForceCancelError`.
- Signal `order_force_cancelled` passes `reason` to receiver. Receiver calls `ensure_force_cancel_disbursements(order, reason)` which creates the appropriate disbursement type.
- `cancellation_payout_to_seller` is a new `Disbursement.Type`. Executed via wallet credit (same as `seller_payout`).
- `full_refund` amount expanded to `rent + handling_fee_amount + deposit`.
- `safety_fraud` additionally records a flag on both parties (Phase C: audit log note only; future: freeze withdraw).

### Disbursement type changes

Current types: `deposit_refund`, `seller_payout`, `full_refund` (3).
Phase C types: `deposit_refund`, `seller_payout`, `full_refund` (expanded), `cancellation_payout_to_seller` (4).

- `ensure_completion_disbursements`: `seller_payout` amount = `rent × (1 − commission_rate)`.
- `ensure_force_cancel_full_refund` → renamed to `ensure_force_cancel_disbursements(order, reason)`: creates `cancellation_payout_to_seller` or `full_refund` based on reason.
- `approve_and_execute_disbursement`: `CANCELLATION_PAYOUT_TO_SELLER` handled in wallet-credit branch (alongside `SELLER_PAYOUT`).
- Deferred: `rent_refund`, `handling_fee_refund`, `handling_fee_retained`, `deposit_deduction_to_seller`.

### Refunded terminal state

- New `REFUNDED` status on Order.
- After each buyer-bound disbursement (`deposit_refund`, `full_refund`) is executed, a `disbursement_executed` signal fires.
- Receiver checks: are all buyer-bound disbursements for this order `EXECUTED`? If yes → `order.mark_refunded()`.
- Seller-bound disbursements (`seller_payout`, `cancellation_payout_to_seller`) do NOT block `refunded`.
- `mark_refunded()` fires `order_refunded` signal.

### Celery + active timers

- Celery + Redis added to dependencies. Celery app configured in settings.
- **Beat schedule** for active timers (all idempotent, re-check DB timestamps):

| Task | Interval | Query | Action |
|---|---|---|---|
| `process_seller_ack_deadlines` | 5 min | `paid` orders, `paid_at + 30min < now` | Auto-cancel + full refund + flag seller |
| `process_login_deadlines` | 5 min | `login_pushed` orders, `paid_at + 1h < now` | Auto-cancel + full refund |
| `process_auto_confirms` | 2 min | `login_pushed` orders, one confirm, `first_confirm + 15min < now` | Auto-confirm silent party → asset_verification |
| `process_asset_verification_expiry` | 2 min | `asset_verification` orders, `started_at + 10min < now` | `start_rental()` → active_rental |

- **Check-on-read** retained for: `complete()` (active_rental → completed on GET order detail), `complete_expired_orders` management command.
- Timer tasks are thin orchestration: query for due orders, call model methods. Business logic stays in the model.

### ListingReservation

- New model: `listing` (FK, PROTECT), `buyer` (FK, PROTECT), `expires_at` (DateTimeField). Inherits `TimeStampedModel`.
- Created in `place_order` with `expires_at = now + 15 min`.
- Released (deleted or deactivated) on `mark_as_paid` (listing → rented).
- Expired reservations swept by check-on-read or a lightweight beat task.

### Concurrency caps

- `place_order` rejects if buyer has ≥ 2 orders in `(paid, login_pushed, asset_verification, active_rental)`.
- `place_order` rejects if buyer has ≥ 1 `pending` order.
- Validation in the service layer, raises `OrderValidationError`.

### Signals (new)

- `order_seller_acked` — fired by `acknowledge_seller()`
- `order_asset_verification_started` — fired by `confirm_login()` on dual confirm
- `order_refunded` — fired by `mark_refunded()`
- `disbursement_executed` — fired by `approve_and_execute_disbursement()` after successful execution

### API endpoints (new)

| Method | Path | Who | Notes |
|---|---|---|---|
| POST | `/api/v1/orders/{id}/acknowledge/` | Seller | paid → login_pushed |
| POST | `/api/v1/orders/{id}/login-qr/` | Buyer | Multipart upload; login_pushed only |
| POST | `/api/v1/orders/{id}/report-asset-mismatch/` | Buyer | asset_verification only; → cancelled + full refund |

Existing endpoints updated: `confirm-login` entry condition changes; `pay` deprecated endpoint unchanged; order detail includes new fields + QR URL.

### Manager Admin

- Force-cancel action requires reason selection (intermediate form or action with parameters).
- Offering admin shows `commission_rate` and `handling_fee_rate` fields.
- Order admin shows new fields (`seller_acked_at`, `asset_verification_started_at`, `force_cancel_reason`, `refunded_at`, commission/handling fee amounts).

---

## Testing Decisions

### What makes a good test

Test **external behavior** through the public API (model methods, service functions), not implementation details. Assert on state transitions, side effects (disbursements created, listing status, wallet balance), and error conditions. Never assert on private methods, query internals, or HTTP response formatting (unless testing the API layer specifically).

### Single seam: service/model layer

All business logic is tested through model methods and service functions — the same seam the existing test suite uses. No new testing seams needed.

| Area | Entry point | Prior art |
|---|---|---|
| FSM transitions | `Order.acknowledge_seller()`, `confirm_login()`, `start_rental()`, `force_cancel(reason)`, `mark_refunded()`, `report_asset_mismatch()` | `test_orders_complete.py`, `test_orders_confirm_login.py` |
| Pricing | `place_order()` — assert snapshot fields on Order | `test_orders.py` |
| Safety rails | `place_order()` — caps rejection; `create_listing()` — deposit bounds | `test_listings.py` |
| Disbursement creation | Signal receivers triggered by FSM transitions | `test_completion_disbursements.py`, `test_force_cancel_disbursement.py` |
| Disbursement execution | `approve_and_execute_disbursement()` | `test_execute_disbursement.py` |
| Timer orchestration | Celery task functions — verify they find the right orders and call the right model methods. Mock `timezone.now()` for deadline tests. | `test_challenger_stress_workflows.py` |

### Modules tested

- `apps/orders/` — FSM transitions, pricing snapshots, safety rails, timer tasks
- `apps/payments/` — disbursement creation (reason-based), execution, refunded transition
- `apps/listings/` — deposit bounds, ListingReservation
- `apps/catalog/` — Offering rate fields

### Timer testing approach

Mock `timezone.now()` (existing pattern in `complete_expired_orders` tests). Celery tasks are called directly as functions (not via Celery worker) in tests — they're synchronous wrappers around model methods. `@transaction.atomic` and `select_for_update` work normally in tests with SQLite.

---

## Out of Scope

- **Overtime deposit deduction tiers** (10%/30%/100%) — deferred; rental ends cleanly at `ends_at`
- **Dispute sub-FSM** (`disputed` / `resolved` statuses) — Manager force-cancel with reason codes covers disputes
- **`login_pushed_stuck` as a persisted status** — computed property instead
- **Auth upgrade** (JWT, SMS, WeChat OAuth H5) — username/password retained
- **KYC** (二要素) — not needed without withdraw flow
- **Wallet/withdraw** — balance exists but no withdraw endpoint
- **Notifications** (push / SA / SMS) — no notification system
- **Manager REST API** (`/admin/` + `/dashboard/` dual mount) — Django Admin only
- **Real WeChat/Alipay gateway adapters** — Fake gateway only
- **Platform app** (IdempotencyKey, AdminAuditLog, NotificationLog, FeatureFlag)
- **Signed URL uploads** — backend-mediated upload only
- **6-factor rent calculation** (哈夫币-based) — seller-set rent retained
- **Granular disbursement types** (`rent_refund`, `handling_fee_refund`, `handling_fee_retained`, `deposit_deduction_to_seller`) — `full_refund` covers the full refund case
- **Commission/handling fee visibility** — rates invisible to users (amounts visible where relevant; exact UX TBD)

---

## Further Notes

- **CONTEXT.md** must be updated with Phase C terms: new Order statuses, Commission, Handling Fee, LoginQrAsset, ListingReservation, Force-cancel reason, Refunded, Pay total update.
- **ADRs to create**: 0009 (Phase C scope), 0010 (hybrid timer strategy), 0011 (force-cancel reason enum).
- **Migration safety**: `active` → `active_rental` rename is a data migration on the `status` field. All existing code referencing `Order.Status.ACTIVE` must be updated to `ACTIVE_RENTAL`.
- **Backward compatibility**: `confirm_login()` entry condition changes from `PAID` to `LOGIN_PUSHED`. Existing orders in `paid` status after migration will need seller ack before login confirm. This is expected — the migration adds the `login_pushed` step to the flow.
- **Phase B compat**: `complete_expired_orders` management command updated to filter on `ACTIVE_RENTAL` instead of `ACTIVE`. The `PAID` filter is retained for edge cases (orders that never got past paid but whose `ends_at` passed).
