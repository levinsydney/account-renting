# Consolidate apps/orders/services.py facade and delete fragmented micro-files

## What to build

Consolidate all Order lifecycle service functions (`place_order`, `pay_order`, `confirm_login`, `complete_order_if_due`, `complete_expired_orders`, `cancel_pending_order`, `force_cancel_order`) into a single facade file at `apps/orders/services.py`.

Delete the 6 fragmented single-function micro-files under `apps/orders/services/`:
- `apps/orders/services/place.py`
- `apps/orders/services/pay.py`
- `apps/orders/services/confirm_login.py`
- `apps/orders/services/complete.py`
- `apps/orders/services/cancel.py`
- `apps/orders/services/force_cancel.py`

Update all DRF view imports, admin actions, management commands, and tests to import order actions exclusively from `apps.orders.services`.

## Acceptance criteria

- [ ] Single facade file created at `apps/orders/services.py` containing all order service actions
- [ ] Directory `apps/orders/services/` and its 6 single-function files deleted
- [ ] All DRF view callers, management commands, and test suites updated to use `from apps.orders import services`
- [ ] No broken imports across the repository
- [ ] `pytest -q` passes clean

## Blocked by

- [docs/issues/008-move-completion-and-cancellation-onto-order-model.md](file:///Users/levi/Desktop/account-renting/docs/issues/008-move-completion-and-cancellation-onto-order-model.md)
