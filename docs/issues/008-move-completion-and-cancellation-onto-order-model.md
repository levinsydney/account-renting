# Move completion and cancellation lifecycle methods onto Order model

## What to build

Add atomic domain methods `complete()`, `cancel(actor)`, and `force_cancel()` directly to the `Order` model in `apps/orders/models.py`.

`complete()` transitions a `PAID` or `ACTIVE` order to `COMPLETED` if `ends_at <= now`. If `ends_at` is in the future or the order is in another status, it returns cleanly without state mutation.

`cancel(actor)` allows the buyer to cancel an order while it is in `PENDING` status. It validates that `actor` is the buyer and raises a `DomainError` if non-buyer or non-pending.

`force_cancel()` allows Manager override to cancel a `PAID` or `ACTIVE` order immediately.

Update existing tests to verify status transitions and validation guards via model methods.

## Acceptance criteria

- [ ] `Order.complete()` implemented with `@transaction.atomic` and due-date check; transitions status to `COMPLETED`
- [ ] `Order.cancel(actor)` implemented with `@transaction.atomic`; validates buyer identity and `PENDING` status
- [ ] `Order.force_cancel()` implemented with `@transaction.atomic`; transitions `PAID`/`ACTIVE` order to `CANCELLED`
- [ ] Model methods raise appropriate `DomainError` subclasses on invalid state transitions or unauthorized actors
- [ ] Unit tests updated to cover all three model methods
- [ ] `pytest -q` passes

## Blocked by

- [docs/issues/007-move-payment-and-login-confirmation-onto-order-model.md](file:///Users/levi/Desktop/account-renting/docs/issues/007-move-payment-and-login-confirmation-onto-order-model.md)
