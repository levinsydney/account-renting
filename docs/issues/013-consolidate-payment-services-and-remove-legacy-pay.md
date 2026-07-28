# Consolidate Payment services into apps/payments/services.py & remove legacy_pay.py

## What to build

Delete deprecated `apps/payments/services/legacy_pay.py`.

Consolidate `checkout.py`, `settle.py`, `disbursements.py`, and `execute_disbursement.py` into a unified `apps/payments/services.py` facade file.

Update all DRF view callers, webhook handlers, admin actions, and tests to import payment actions exclusively from `apps.payments.services`.

## Acceptance criteria

- [ ] `apps/payments/services/legacy_pay.py` deleted
- [ ] Single facade file created at `apps/payments/services.py`
- [ ] Directory `apps/payments/services/` micro-files removed or cleanly wrapped by `apps.payments.services`
- [ ] All caller imports updated across views, admin, and tests
- [ ] `pytest -q` passes clean

## Blocked by

- [docs/issues/012-decouple-disbursement-creation-via-django-signals.md](file:///Users/levi/Desktop/account-renting/docs/issues/012-decouple-disbursement-creation-via-django-signals.md)
