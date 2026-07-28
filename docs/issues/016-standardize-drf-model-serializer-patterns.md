# Standardize DRF ModelSerializer read/write patterns in API layers

## What to build

Standardize DRF serializers across `apps/orders/api/`, `apps/listings/api/`, `apps/payments/api/`, and `apps/users/api/` following DDD / Django REST Framework best practices:

- **Read Serializers**: Inherit from `serializers.ModelSerializer` with explicit `fields` mapping directly from domain models, including calculated model properties (`pay_total`, rental duration).
- **Write Serializers**: Inherit from `serializers.Serializer` or `serializers.ModelSerializer` for request validation, passing validated data directly to model domain methods (`order.mark_as_paid()`, `order.confirm_login()`, `order.cancel()`, `order.complete()`) or service actions.
- Ensure all serializer field names strictly conform to ubiquitous language terms defined in `GLOSSARY.md` / `CONTEXT.md`.

## Acceptance criteria

- [ ] All API read serializers (`OrderSerializer`, `ListingSerializer`, `PaymentSerializer`, `DisbursementSerializer`) use `ModelSerializer` with explicit field definitions
- [ ] API write serializers validate input and delegate execution cleanly to domain model methods or service functions
- [ ] Serializer field names aligned with ubiquitous terms
- [ ] All API endpoint tests pass cleanly (`pytest -q`)

## Blocked by

- [docs/issues/015-add-lifecycle-model-abstract-base-and-system-check.md](file:///Users/levi/Desktop/account-renting/docs/issues/015-add-lifecycle-model-abstract-base-and-system-check.md)
