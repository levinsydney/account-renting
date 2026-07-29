# 0011. Force-cancel reason enum with fixed money paths

## Status

Accepted

## Context

In Phase B, Manager force-cancel was a single operation with no reason — it always created a `full_refund` to the buyer. This is insufficient for production:

- If the **buyer** is at fault (e.g., abused the account), the **seller** should be compensated — the buyer should not get a full refund.
- If the **seller** is at fault (e.g., account didn't match), the buyer should get a full refund.
- Money paths must be **deterministic** — no Manager should have to make a custom disbursement decision.

## Decision

Force-cancel requires a **reason** from a fixed 6-code enum. Each reason maps to a predetermined money path:

| Reason | Money path | Disbursement type |
|--------|-----------|-------------------|
| `buyer_fault` | Rent net commission + deposit → seller wallet | `cancellation_payout_to_seller` |
| `seller_fault` | Rent + handling fee + deposit → buyer (gateway refund) | `full_refund` |
| `mutual_agree` | Same as seller_fault | `full_refund` |
| `platform_error` | Same as seller_fault | `full_refund` |
| `safety_fraud` | Same as seller_fault | `full_refund` |
| `other` | **Rejected** — no money path | N/A |

The `other` code exists in the enum but is explicitly rejected by `force_cancel()`. This ensures money paths are never ambiguous — a Manager must pick a concrete reason.

`report_asset_mismatch` (buyer-initiated cancel during verification) fires the same signal with `seller_fault` — the seller provided a mismatched account, so the buyer gets a full refund.

## Consequences

- `force_cancel(reason)` is a breaking change — all callers must provide a reason.
- A new disbursement type `cancellation_payout_to_seller` is added, executed via wallet credit (same as `seller_payout`).
- The Admin force-cancel action uses an intermediate page with a reason dropdown (excludes `other`).
- `report_asset_mismatch` reuses the `order_force_cancelled` signal with `seller_fault` — no separate signal or disbursement function needed.
- Future reasons can be added to the enum without changing the signal/receiver architecture.
