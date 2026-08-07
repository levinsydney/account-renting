# API conventions (DRF)

Load when adding or changing endpoints, serializers, or HTTP error mapping.

## Surface

- Prefix: `/api/v1/`
- Auth today: JWT (`simplejwt`) username/password **dev/test identity shim**. Open register: `ALLOW_OPEN_REGISTRATION` (on local/test, **off** beta).
- Product login targets (SMS / WeChat) are **not built** — do not pretend they exist in API design.

## Language in paths and fields

| Use | Avoid |
|-----|--------|
| `personal` / `me` for the logged-in user’s home | Calling buyer/seller home a **dashboard** |
| Manager monitoring language / Admin for ops | Putting “我的” under `/dashboard/` |
| Ubiquitous terms from GLOSSARY | `Customer`, `booking`, rates as buyer-facing secrets |

**Do not expose** `commission_rate` or `handling_fee_rate` in API responses. Amounts where relevant are fine (`handling_fee_amount`, `pay_total`).

## Serializer pattern

| Direction | Pattern |
|-----------|---------|
| **Read** | `serializers.ModelSerializer` with explicit `fields` (and `read_only_fields` when the whole payload is read-only). Include computed properties the domain already defines (`pay_total`, URLs). |
| **Write** | `Serializer` or narrow `ModelSerializer` for input validation only → pass validated data to **service functions** or **model domain methods**. Views do not re-implement policy. |

Field names must match ubiquitous language.

## Views

- Prefer explicit `APIView` (or thin viewsets if already present) as **HTTP adapters**.
- Permission: default authenticated for user actions; staff/Admin for Manager ops.
- After write: return the read serializer for the updated entity.
- **Check-on-read**: e.g. Order detail may call `order.complete()` for passive timer enforcement (ADR 0010).

## Errors

- Services raise `common.errors.DomainError` (or a thin subclass) with `message`, optional `field`, optional `forbidden=True`.
- Translation is **once** in `common.exception_handler.domain_exception_handler`:
  - `forbidden` → HTTP 403 `{"detail": ...}`
  - else → HTTP 400 `{field: [message]}` (default field `"detail"`)
- Do not catch DomainError in every view to build Response objects ad hoc.
- Non-DomainError → DRF default handler.

## Auth endpoints (shim)

| Method | Path | Notes |
|--------|------|--------|
| POST | `/auth/register/` | 403 when open register off |
| POST | `/auth/token/` | access + refresh |
| POST | `/auth/token/refresh/` | |
| GET | `/me/` | |
| GET | `/personal/summary/` | 我的 counts + wallet `balance` |

## Preferred pay HTTP path

```
POST /orders/{id}/payments/     # checkout: create Payment
POST /payments/fake/webhook/    # inbound payment via Fake gateway
```

Legacy one-shot `POST /orders/{id}/pay/` is gated by `ALLOW_LEGACY_ONE_SHOT_PAY` (off in base/beta). Prefer create + webhook; see [`money.md`](money.md).
