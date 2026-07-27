# PRD — Phase B: Money rails (private beta)

| Field | Detail |
|---|---|
| Version | 1.0 |
| Date | 2026-07-15 |
| Status | **Accepted (scope locked)** |
| Builds on | [prd-phase-a.md](./prd-phase-a.md), Phase A code |
| Glossary | [CONTEXT.md](../CONTEXT.md) |
| Decisions | [docs/adr/0008-phase-b-money-first.md](./adr/0008-phase-b-money-first.md) |

---

## 1. Goal

Replace Phase A **simulated pay** with a **real payment architecture**:

- Pluggable **PaymentGateway** (Fake now; WeChat Pay H5 + Alipay H5 **placeholders** for production later)
- Persist **Payment** / webhook attempts; idempotent callbacks
- After successful charge, **money leaving the platform requires Manager approval** (Disbursement)
- Keep Phase A rental lifecycle (listing → order → paid → confirm → complete)

**Not Phase B:** chat, CS, WebSocket, in-app QR, dynamic attributes, multi-service FSMs, full forfeit/overtime matrices, live merchant API calls without config.

---

## 2. Gateway strategy

| Adapter | Phase B |
|---|---|
| **FakePaymentGateway** | Default. Create payment → mark payable; `POST` simulate-success webhook (or admin “mark paid”). Refund no-ops with logged external ids. |
| **WeChatPayGateway** | Skeleton + settings keys + “not configured” errors. No production traffic until env set. |
| **AlipayGateway** | Same as WeChat skeleton. |

**Buyer checkout flow (API):**

1. Order `pending`  
2. `POST /orders/{id}/payments/` → creates `Payment`, returns stub checkout info (`payment_id`, `provider`, `client_payload`)  
3. Provider success → webhook / simulate → order `paid` + listing `rented` + first-pay-wins (reuse Phase A side effects)  
4. Deprecate/remove direct `POST …/pay/` sim endpoint **or** make it call Fake gateway only in DEBUG  

---

## 3. Money matrix (hybrid)

### 3.1 No Manager needed

| Situation | Behavior |
|---|---|
| Buyer cancel while order `pending` (never charged) | Status cancel only |
| Payment never succeeds | Order stays `pending` until cancel/timeout (optional timeout ticket) |

### 3.2 Manager approval required (Disbursement)

After order has a **successful Payment**, any outbound money:

| Situation | Disbursement type(s) | Notes |
|---|---|---|
| Order `completed` (rental ended cleanly) | `deposit_refund` (buyer), `seller_payout` (seller wallet) | Two rows; each needs approve |
| Manager force-cancel on `paid`/`active` | `full_refund` (rent + deposit to buyer) | Phase B simple path; no partial yet |
| Future: buyer cancel after paid | Out of scope unless promoted | Phase A: buyer cannot cancel after paid |

**Seller payout:** credits `User.balance` (add field if missing) on **approve+execute** — no live withdraw gateway in Phase B (withdraw stays stub/disabled or “request only”).

**Commission / handling fee:** **not** in Phase B (keep 0). Pay total remains **rent + deposit**.

### 3.3 Disbursement states

`pending_approval` → `approved` → `executed` | `failed`  
or `rejected` (with reason).

Manager: Django Admin (and optional thin REST later). Approve runs gateway refund or wallet credit via service.

---

## 4. Domain additions

| Entity | Purpose |
|---|---|
| **Payment** | Links Order; amount; provider; status (`created`/`succeeded`/`failed`); external ids |
| **PaymentEvent** | Webhook/raw payload audit (optional thin) |
| **Disbursement** | Money-out intent; type; amount; party; state; links Order/Payment |
| **User.balance** | Decimal ≥ 0 for seller credits |

Keep rent/deposit snapshots on Order (Phase A).

---

## 5. API surface (Phase B)

| Method | Path | Notes |
|---|---|---|
| POST | `/api/v1/orders/{id}/payments/` | Start pay (Fake or configured provider) |
| GET | `/api/v1/payments/{id}/` | Status for polling |
| POST | `/api/v1/payments/fake/webhook/` | Dev/stub success/fail (auth: secret or DEBUG) |
| POST | `/api/v1/payments/wechat/notify/` | Placeholder receiver |
| POST | `/api/v1/payments/alipay/notify/` | Placeholder receiver |
| GET | `/api/v1/admin/disbursements/` | Optional; Admin may suffice |
| POST | `/api/v1/admin/disbursements/{id}/approve/` | Optional if Admin actions call services |

Remove or alias Phase A `POST /orders/{id}/pay/` → Fake payment + auto-succeed in DEBUG only (document).

---

## 6. Side effects (must match Phase A pay)

On **Payment succeeded** (same as old sim pay):

- Order → `paid`, `paid_at`, `ends_at`  
- Listing → `rented`  
- Sibling `pending` orders cancelled  
- Row locks / first-pay-wins  

On **complete** (existing timer):

- Order → `completed`, listing freed  
- **New:** create Disbursements `deposit_refund` + `seller_payout` (`pending_approval`) — do **not** auto-execute  

On **force-cancel** (Admin):

- Order cancelled, listing freed  
- **New:** create `full_refund` Disbursement `pending_approval` if payment succeeded  

---

## 7. Security / ops

- Webhook endpoints: shared secret / signature stubs; idempotent on external id  
- Never log full card/PII; Fake payloads only  
- Feature flags: `payments.fake`, `payments.wechat`, `payments.alipay` (env)  
- Settings: placeholder env vars for WeChat/Alipay app id, mch id, keys  

---

## 8. Out of scope (explicit)

- Live WeChat/Alipay until env + merchant ready  
- Partial refunds, commission, handling fee, overtime deposit tiers  
- Chat, CS, QR, WebSocket, KYC 二要素, withdraw to bank  
- Multi-game pricing algorithms  

---

## 9. Done when

- Buyer can pay via Fake gateway; order becomes `paid` with locks/first-wins  
- Complete + force-cancel create Disbursements; Manager approve executes stub refund / wallet credit  
- WeChat/Alipay modules exist as placeholders with clear “not configured”  
- Tests cover payment succeed, idempotent webhook, first-pay-wins, disbursement approve  

---

## 10. Implementation slices (ticket outline)

See `.scratch/phase-b/issues/` after publish.

1. Payments app + gateway interface + Fake  
2. Create payment API + webhook → paid side effects  
3. User.balance + Disbursement model + Admin  
4. Complete creates deposit_refund + seller_payout  
5. Force-cancel creates full_refund  
6. Approve/execute disbursement  
7. WeChat/Alipay placeholder adapters + settings  
8. Deprecate raw sim-pay; README Phase B  
