# Money: inbound payment vs outbound disbursement

Load when touching payments, gateways, disbursements, force-cancel money, or wallet balance. ADRs: [0014 outbound disbursement](../adr/0014-settlement-module-money-out.md), [0018 inbound payment](../adr/0018-payment-capture-money-in.md), [0019 naming](../adr/0019-inbound-payment-outbound-disbursement-naming.md), [0011 force-cancel reasons](../adr/0011-force-cancel-reason-enum.md).

## Vocabulary (hard)

| Term | Means |
|------|--------|
| **Payment** | Inbound charge attempt (provider + amount + status) |
| **Checkout** | Create Payment + gateway client payload only — not the whole pay story |
| **Inbound payment** | Money-in: mark Payment succeeded; ensure Order becomes **paid** (with listing free-for-pay assert). Module: `inbound_payment` |
| **Outbound disbursement** | Money-out module only: queue / execute / reject Disbursements; refunded honesty. Module: `outbound_disbursement` |
| **Disbursement** | Money-out intent row; Manager approves before execute |
| **Disbursement recipe** | Force-cancel money intent only (`full_refund_to_buyer` \| `cancellation_payout_to_seller`) |
| **Force-cancel reason** | Blame/audit enum on Order — **not** a disbursement type |

Never use “settle”, “Settlement”, or “payment capture” for live product language. Direction first: **inbound** vs **outbound**.

## Pay total

```
pay_total = rent + handling_fee_amount + deposit
```

Rates snapshotted onto the Order at place from Offering. Rates are not buyer/seller API fields.

## Preferred money-in flow

Default `PAYMENT_GATEWAY=fake`. Do not wire live WeChat/Alipay until configured.

1. Buyer `POST .../orders/{id}/payments/` → checkout creates Payment.
2. Fake webhook (or real notify later) → **inbound payment** marks Payment succeeded and drives Order `paid`.
3. Listing availability reacts on `order_paid` (rented, release hold, supersede sibling pendings). Inbound payment does **not** call listing `on_paid` directly.

`simulate_pay` / legacy one-shot pay are thin adapters over create + inbound confirm when enabled.

### Inbound payment rules

- Idempotent re-entry may re-call `Order.mark_as_paid` for recovery.
- Both inbound payment and `mark_as_paid` use listing availability **`assert_free_for_pay`**.
- Inbound payment does not own outbound disbursement.

## Money-out (outbound disbursement)

Public functions in `apps.payments.services.outbound_disbursement` (also re-exported): e.g. `on_order_completed`, `on_order_force_cancelled`, `execute`, `reject`.

| When | Disbursements |
|------|----------------|
| Order **completed** | `deposit_refund` (buyer), `seller_payout` (seller, rent net commission) — start `pending_approval` |
| Force-cancel recipe **full_refund_to_buyer** | `full_refund` (rent + handling + deposit → buyer) |
| Force-cancel recipe **cancellation_payout_to_seller** | `cancellation_payout_to_seller` (rent net commission + deposit → seller) |

Manager executes/rejects in Admin. Money-out is **not** auto after charge.

### Force-cancel reason → recipe (Order owns the map)

| Force-cancel reason | Disbursement recipe |
|---------------------|-------------------|
| `buyer_fault` | `cancellation_payout_to_seller` |
| `seller_fault`, `mutual_agree`, `platform_error`, `safety_fraud` | `full_refund_to_buyer` |
| `other` | **Rejected** — money path must never be ambiguous |

Outbound disbursement branches on **recipe only**. It never re-interprets blame.

### Refunded honesty

Order → `refunded` only after **buyer-bound** disbursements (`deposit_refund`, `full_refund`) are **executed**. Seller-bound payouts do not block `refunded`.

## Wallet

Seller (and refund) balance lives on user profile (`UserProfile.balance`). `seller_payout` / relevant executes credit balance under Fake gateway rules; live provider execute is future work.
