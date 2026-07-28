# Project: Account Renting Codebase Audit & Refactoring

## Architecture
- Django monolithic API layout:
  - `apps/`: Domain modules (`catalog`, `listings`, `orders`, `payments`, `users`, `dashboard`).
  - `common/`: Cross-cutting infrastructure (`errors.py`, `checks.py`, `models.py`, `views.py`, `exception_handler.py`).
  - `config/`: Configuration settings and root URL routing (`config/settings/`, `config/urls.py`).
  - `tests/`: Project test suite (21 test files).

## Code Layout
- `apps/catalog/`: Game & item attribute definitions, catalog verification services, views, serializers.
- `apps/listings/`: Game account listings, lifecycle service, receivers, views, serializers, admin.
- `apps/orders/`: Orders, state machine model methods, order creation/fulfillment services, views, signals.
- `apps/payments/`: Payment gateways, checkout, disbursements, models, views.
- `apps/users/`: Custom User model, authentication, profile summary.
- `common/`: Infrastructure, custom system checks, base `TimeStampedModel`, `DomainError` base exception class, custom exception handler.

## Feature / Audit Inventory
| # | Scope Item / Issue | Description | Milestone | Source |
|---|--------------------|-------------|-----------|--------|
| 1 | Dead Imports Cleanup | Remove unused `order_cancelled` in `apps/listings/receivers.py` and unused exception imports in `apps/orders/services.py` | M1 | survey |
| 2 | Domain Exception Alignment | Refactor `ListingLifecycleError` in `apps/listings/services/lifecycle.py` to inherit from `common.errors.DomainError` | M1 | survey |
| 3 | Admin Error Formatting Consistency | Align error formatting in `apps/listings/admin.py` to `{exc.message}` matching OrderAdmin and DisbursementAdmin | M1 | survey |
| 4 | Orders Service Redundancy Cleanup | Refactor pass-through wrappers and duplicate `pay_order` alias in `apps/orders/services.py`, updating callers/tests | M2 | survey |
| 5 | Unused App Stub Cleanup | Remove empty `apps/dashboard` stub module and unregister from `config/settings/base.py` | M2 | survey |
| 6 | Stale Bytecode Cleanup | Clean stale pyc file `tests/__pycache__/test_attribute_definitions...` | M2 | survey |
| 7 | Full Test Suite Verification | Verify `.venv/bin/pytest -q` passes 100% success and `python manage.py check` passes 0 issues | M3 | survey |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | M1: Code Hygiene & Exception Alignment | Clean dead imports in `apps/listings/receivers.py` & `apps/orders/services.py`, refactor `ListingLifecycleError` inheritance to `DomainError`, align `ListingAdmin` error formatting | none | DONE |
| 2 | M2: Service Redundancy & Stub Cleanup | Refactor `apps/orders/services.py` pass-throughs/duplicate aliases, remove empty `apps/dashboard` stub & settings registration, clean stale pyc artifacts | M1 | DONE |
| 3 | M3: Verification & Forensic Audit | Run pytest suite (100% pass), run `python manage.py check` (0 issues), run Forensic Integrity Audit | M1, M2 | DONE |




## Interface Contracts
- `common.errors.DomainError`: Base domain exception with `message`, `forbidden`, `field`.
- `apps.orders.models.Order`: Order status state machine methods (`mark_as_paid`, `confirm_login`, `complete`, `cancel`, `force_cancel`).
- `apps.listings.services.lifecycle.ListingLifecycleError`: Inherits from `DomainError`.
