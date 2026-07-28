# Handle Disbursement creation upon order completion/cancellation via Django signals

## What to build

Create `apps/payments/receivers.py` to handle `apps.orders` signals and trigger money-out disbursements:
- `@receiver(order_completed)`: invokes `ensure_completion_disbursements(order=order)` to idempotently queue deposit refund and seller payout records.
- `@receiver(order_force_cancelled)`: invokes `ensure_force_cancel_full_refund(order=order)` to idempotently queue a full refund record.

Connect receivers in `apps/payments/apps.py` `ready()`.

Remove direct disbursement helper imports from `apps/orders`.

## Acceptance criteria

- [ ] `apps/payments/receivers.py` created with signal handlers for `order_completed` and `order_force_cancelled`
- [ ] `apps/payments/apps.py` updated to connect receivers in `ready()`
- [ ] Direct disbursement imports removed from `apps/orders`
- [ ] Unit tests added in `apps/payments/tests/` verifying disbursements are created when order signals fire
- [ ] `pytest -q` passes

## Blocked by

- [docs/issues/010-define-custom-django-signals-for-order-lifecycle.md](file:///Users/levi/Desktop/account-renting/docs/issues/010-define-custom-django-signals-for-order-lifecycle.md)
