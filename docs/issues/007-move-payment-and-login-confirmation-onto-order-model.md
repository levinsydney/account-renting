# Move payment and login confirmation logic onto Order model

## What to build

Add atomic domain methods `mark_as_paid()` and `confirm_login(actor)` directly to the `Order` model in `apps/orders/models.py`. 

`mark_as_paid()` transitions a `PENDING` order to `PAID`, sets `paid_at` to the current time, and computes `ends_at` as `paid_at + rental_days`. It raises an `OrderPayError` (or `DomainError`) if the order is not in `PENDING` status.

`confirm_login(actor)` records dual login confirmation for either the buyer or seller on a `PAID` order. When both parties have confirmed, the status automatically transitions to `ACTIVE`. It is idempotent if the same actor confirms multiple times while paid/active, and raises a `DomainError` if an unauthorized user attempts to confirm.

Update existing tests to verify status transitions, timestamp accuracy, and validation guards via model methods.

## Acceptance criteria

- [ ] `Order.mark_as_paid()` implemented with `@transaction.atomic` and status validation; sets `paid_at` and `ends_at`
- [ ] `Order.confirm_login(actor)` implemented with `@transaction.atomic`; sets `buyer_confirmed_at`/`seller_confirmed_at` and updates status to `ACTIVE` when both are present
- [ ] Model methods raise appropriate `DomainError` subclasses on invalid state transitions or unauthorized actors
- [ ] Existing unit tests updated to test `mark_as_paid()` and `confirm_login()` on `Order` directly
- [ ] `pytest -q` passes

## Blocked by

None - can start immediately
