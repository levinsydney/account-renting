# Define custom Django signals in apps/orders/signals.py

## What to build

Create `apps/orders/signals.py` defining custom Django signals for Order lifecycle events:
- `order_paid = Signal()` — emitted when an order transitions to `PAID`
- `order_completed = Signal()` — emitted when an order transitions to `COMPLETED`
- `order_cancelled = Signal()` — emitted when an order is cancelled by buyer
- `order_force_cancelled = Signal()` — emitted when an order is force-cancelled by manager

Update `Order` model methods (`mark_as_paid`, `complete`, `cancel`, `force_cancel`) to send these signals upon successful status transitions.

## Acceptance criteria

- [ ] `apps/orders/signals.py` created with `order_paid`, `order_completed`, `order_cancelled`, and `order_force_cancelled` signals
- [ ] `Order.mark_as_paid()` sends `order_paid` signal with `order` kwarg
- [ ] `Order.complete()` sends `order_completed` signal with `order` kwarg
- [ ] `Order.cancel()` sends `order_cancelled` signal with `order` kwarg
- [ ] `Order.force_cancel()` sends `order_force_cancelled` signal with `order` kwarg
- [ ] Unit tests added verifying signals fire on state transitions
- [ ] `pytest -q` passes

## Blocked by

- [docs/issues/009-unify-orders-services-facade-and-remove-micro-files.md](file:///Users/levi/Desktop/account-renting/docs/issues/009-unify-orders-services-facade-and-remove-micro-files.md)
