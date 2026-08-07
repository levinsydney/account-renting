# Manager playbook (Django Admin)

Private-beta operations for **Managers** (staff Users). Product surface is **API + Admin**; the thin React app is a test harness only.

Domain language: [GLOSSARY.md](../GLOSSARY.md), [CONTEXT.md](../CONTEXT.md).

---

## Preconditions

1. Catalog seeded (`loaddata delta_force` or `setup_game`).
2. You have a staff/superuser account (`createsuperuser`).
3. Timers: Celery worker + Beat + Redis recommended (see [BETA_RUNBOOK.md](BETA_RUNBOOK.md)). Without Beat, some deadlines only run on check-on-read or management commands.

Admin: `/admin/`

---

## 1. Listing review (supply)

| Goal | Action |
|------|--------|
| Seller submitted offer | Listing status `pending_review` |
| Make orderable | Open Listing → set status **active** (or use existing approve action if present) |
| Reject | Set status **rejected** |
| Off market | **archived** |

Buyers only place Orders on **active** Listings. After pay, Listing becomes **rented** (occupancy).

---

## 2. Order force-cancel (with reason)

Use when a paid (or later) rental must stop with a money path.

1. Admin → **Orders** → select Order(s).
2. Action **force cancel with reason** (intermediate form).
3. Choose **force-cancel reason** (blame/audit). Never use free text as the money type.

| Force-cancel reason | Disbursement recipe | Money-out |
|---------------------|-------------------|-----------|
| `buyer_fault` | `cancellation_payout_to_seller` | Seller gets rent net commission + deposit |
| `seller_fault` | `full_refund_to_buyer` | Buyer full refund (rent + handling + deposit) |
| `mutual_agree` | `full_refund_to_buyer` | same |
| `platform_error` | `full_refund_to_buyer` | same |
| `safety_fraud` | `full_refund_to_buyer` | same (+ fraud note on parties) |
| `other` | **Rejected** | Do not cancel — money path must never be ambiguous |

Order maps reason → **Disbursement recipe**; Outbound disbursement queues a **Disbursement** and does not re-interpret blame.

---

## 3. Start rental

If asset verification should proceed to play and the automatic path did not:

- Admin → Orders → **start rental** (`asset_verification` → `active_rental`) when available.

Rental still completes at `ends_at` (timer / check-on-read / `complete_expired_orders`).

---

## 4. Outbound disbursement (money-out)

After **completed** or force-cancel with payment:

1. Admin → **Disbursements**.
2. Review type: `deposit_refund`, `seller_payout`, `full_refund`, `cancellation_payout_to_seller`.
3. **Approve and execute** (gateway refund for buyer-bound types under Fake; wallet credit for seller payouts).
4. Or **Reject** with reason.

**Refunded honesty:** Order becomes `refunded` only after buyer-bound disbursements (`deposit_refund`, `full_refund`) are **executed**. Seller payouts do not block `refunded`.

---

## 5. Stuck-order matrix

| Symptom | Typical cause | What to do |
|---------|---------------|------------|
| `paid`, seller silent | Seller ack timeout | Wait for Beat `process_seller_ack_deadlines` or force-cancel if policy requires |
| `login_pushed`, no QR / confirms | Buyer/seller idle | Login deadline / auto-confirm tasks; or force-cancel with reason |
| `is_login_stuck` (computed) | Past `login_deadline_at` | Ops: contact parties or force-cancel |
| `asset_verification` stuck | Window not expired | Wait verification expiry task or start rental / mismatch already reported |
| `completed`, no money movement | Disbursements pending | Execute Disbursements in Admin |
| `cancelled`, buyer still unpaid path | No succeeded Payment | No Disbursement expected |
| Want Fake pay in beta | Gateway must be `fake` + webhook secret | See BETA_RUNBOOK; Fake webhook fails if gateway ≠ fake |

---

## 6. Users when open register is off

Beta settings set `ALLOW_OPEN_REGISTRATION=False`. Password register is a **dev/test identity shim**, not product login (SMS / WeChat later).

- Create invited Users in Admin or `createsuperuser`.
- JWT username/password still works for those accounts until product auth lands.

---

## 7. Do not

- Treat Django Admin as the domain role name (role = **Manager**).
- Pass force-cancel reason into money logic as if it were a Disbursement type.
- Use Fake webhook when `PAYMENT_GATEWAY` is wechat/alipay.
- Expect the React app to be the private-beta product UI.
