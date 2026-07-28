# Add LifecycleModel abstract base in common/models.py and System Check

## What to build

Create an abstract base class `LifecycleModel` in `common/models.py` (inheriting from `TimeStampedModel`) for domain models that follow lifecycle status transitions (`Order`, `Listing`, `Payment`, `Disbursement`).

`LifecycleModel` defines:
- `status = models.CharField(max_length=32, db_index=True)`
- Common status query helper methods / properties where applicable.

Add Django System Check `check_ubiquitous_language_naming` in `common/checks.py` (error code `common.E011`) registered under `Tags.models`. The check verifies that:
1. All models with lifecycle fields name the field `status` with choices inner class `Status`.
2. Model fields do not use forbidden non-domain aliases (`state`, `customer`, `ad`, `booking`).

Retrofit `Order`, `Listing`, `Payment`, and `Disbursement` to inherit from `LifecycleModel`.

## Acceptance criteria

- [ ] `LifecycleModel` abstract base created in `common/models.py`
- [ ] `Order`, `Listing`, `Payment`, and `Disbursement` inherit from `LifecycleModel`
- [ ] `common/checks.py` includes `check_ubiquitous_language_naming` (`common.E011`) registered under `Tags.models`
- [ ] `python manage.py check` passes with 0 errors
- [ ] `pytest -q` passes clean

## Blocked by

- [docs/issues/014-create-glossary-and-formalize-ubiquitous-language.md](file:///Users/levi/Desktop/account-renting/docs/issues/014-create-glossary-and-formalize-ubiquitous-language.md)
