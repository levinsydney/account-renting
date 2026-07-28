# Handle Listing status changes and sibling order eviction via Django signals

## What to build

Create `apps/listings/receivers.py` to handle `apps.orders` signals and manage listing occupancy:
- `@receiver(order_paid)`: transitions `Listing` to `RENTED` and cancels competing `PENDING` orders for the listing.
- `@receiver(order_completed)`: transitions `Listing` back to `ACTIVE` if still `RENTED`.
- `@receiver(order_force_cancelled)`: transitions `Listing` back to `ACTIVE` if `RENTED`.

Connect receivers in `apps/listings/apps.py` `ready()`.

Remove all direct `Listing` queries, status updates, and sibling order eviction logic from `apps/orders`.

## Acceptance criteria

- [ ] `apps/listings/receivers.py` created with signal handlers for `order_paid`, `order_completed`, and `order_force_cancelled`
- [ ] `apps/listings/apps.py` updated to connect receivers in `ready()`
- [ ] Direct `Listing.objects` mutations removed from `apps/orders`
- [ ] Unit tests added in `apps/listings/tests/` verifying listing status updates when signals fire
- [ ] `pytest -q` passes

## Blocked by

- [docs/issues/010-define-custom-django-signals-for-order-lifecycle.md](file:///Users/levi/Desktop/account-renting/docs/issues/010-define-custom-django-signals-for-order-lifecycle.md)
