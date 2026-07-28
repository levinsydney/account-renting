# Backend PRD — Phase 1 Only (Slim)

| Field | Detail |
|---|---|
| Document Version | 0.3 (Q1–Q18 decided) |
| Date | 2026-07-13 |
| Status | **Accepted for engineering — all open questions resolved** |
| Supersedes for Phase 1 | Read this first; full detail still in [backend.md](./backend.md) |
| Source intent | [rough ideas.md](./rough%20ideas.md) |
| Full PRD | [backend.md](./backend.md) v3.4a |

> **How to use this doc:** This is the Phase-1 build contract. Where it conflicts with `backend.md` (e.g. QR in Phase 1, OAuth state binding, dual admin paths), **this document wins** until `backend.md` is reconciled.

---

## 0. One-page Phase 1 cut

### In scope (ship)

| Area | What ships |
|---|---|
| Auth | WeChat OAuth H5 + phone SMS; JWT; **server-stored OAuth `state`** (not IP-bound); logout / revoke-all |
| Roles | Guest, User (buyer+seller same account), Manager |
| Catalog | One game: **三角洲行动**; one service type: **rental** |
| Listings | Create → admin review → active; lifecycle actions; screenshots; deposit by seller |
| Orders | Full rental FSM (REST + Celery); **in-app login QR** (no chat) |
| Payments | **Real** WeChat Pay H5 + Alipay H5 |
| KYC | **Third-party 二要素** (name + ID) before high-value withdraw gate |
| Money ops | All money-moving Disbursements **manager-approved**; wallet + withdraw |
| Manager API | **Canonical** `/api/v1/admin/*` **+ alias** `/api/v1/dashboard/*` |
| Notifications | Browser push / WeChat SA / SMS (Celery); no WebSocket |
| Admin | Django Admin + manager REST; disbursement queue with **business-hours SLA** |
| Async | Celery timers, webhooks, notifications |
| Launch posture | **Private beta** with ToS + risk disclaimer (not publisher-endorsed) |

### Out of scope (Phase 2+)

- Real-time chatbox / Django Channels / WebSocket  
- CS agent pool, online status, round-robin  
- Face ID; mid-session rental extension; multi-game product push  
- Non-rental service types (陪玩, 账号买卖, boosting)  
- Mobile admin app UI (REST is the bridge)  
- Public scale marketing until legal review for broader launch (Q15)

### Phase 1 substitutes (actors)

| Flow | Phase 1 mechanism |
|---|---|
| System messages | Notifications (push / SA / SMS), not chat |
| “Call Seller” | REST → push/SMS |
| Login QR | Order-scoped upload + order detail for seller |
| Asset mismatch / damage | REST + evidence → **Manager** |
| Stuck login / no-show | Timers + manager notify + auto rules |
| CS escalation | Manager notification + Admin action |

---

## 1. Goals & non-goals

### Goals

1. End-to-end **三角洲行动** rental for **private beta**: browse → order → pay → seller ack → QR login → confirm → asset verify → play → complete → deposit/payout.  
2. Transparent pricing: rent (6-factor), handling fee, commission, mandatory deposit.  
3. Manager operates without CS; every disbursement approved under **business-hours SLAs**.  
4. Real payment rails + 二要素 KYC for withdraw trust.

### Non-goals (Phase 1)

- Real-time messaging / chat rooms  
- Multi-game content launch  
- Auto-execute refunds without manager  
- Public unrestricted launch without further legal sign-off  

### Success metrics & ops SLAs — Q14

| Metric | Target |
|---|---|
| Free-cancel / seller-no-show refund path: Disbursement **approved** | **p95 ≤ 4 business hours** |
| Dispute / partial-deduction decisions | **≤ 1 business day** |
| Backlog alert | **> 20** pending Disbursements **or** any item age **> 24 h** |
| Payment webhook success | **> 99.9%** rolling 1h / 6h (ops target) |
| Happy-path order (no manager force-fix) | Track; no hard gate for beta |

**Business hours (default):** Mon–Fri 10:00–22:00 Asia/Shanghai (adjust in ops config). Weekends optional on-call; not required for p95 free-cancel target unless you extend hours in config.

---

## 2. Roles (Phase 1)

| Role | Capabilities |
|---|---|
| **Guest** | Browse; rent + deposit visible; **handling fee hidden** |
| **Buyer** | Order, pay, cancel, upload login QR, confirm login, report mismatch |
| **Seller** | Listings, ack, view QR, confirm login, damage / no-damage, withdraw (KYC-gated) |
| **Manager** | Users, listings, force-cancel (enum reasons), disputes, disbursements, configs |
| **CS** | Not in Phase 1 |

Same account may be buyer and seller; cannot order own listing. **≥ 2 managers** before go-live (SoD on deposit deductions).

---

## 3. Domain model (minimal)

| Entity | Phase 1 note |
|---|---|
| User + UserProfile | Auth, balance, KYC fields, WeChat bind |
| Game / ServiceType / GameServiceConfig | Seed: 三角洲 × rental only |
| Listing | `account_hash` partial uniqueness; attributes JSON |
| Order + RentalSession | FSM + all rental timers; single-confirm auto deadline |
| LoginQrAsset | Order-scoped QR image metadata |
| ListingReservation | 15 min hold |
| Transaction / Deposit / Disbursement | Money; force-cancel `reason` code on related cancel path |
| DisputeEvidence | Manager-direct |
| **IdempotencyKey** | **`platform` app only** (Q18) |
| NotificationLog / AdminAuditLog / FeatureFlag | `platform` |

**Not Phase 1:** ChatRoom, Message, CS assignment.

---

## 4. Pricing (三角洲行动 rental)

| Item | Rule |
|---|---|
| **Rent** | 6-factor on 哈夫币 (万); ceil to ¥ |
| **Duration** | ceil(havoc_coins_wan / daily_depreciation_wan) days |
| **Daily depreciation default** | 2000万 |
| **Commission** | Default 5%; applies to normal payout **and** forfeit rent (Q6) |
| **Handling fee** | Default 5% of rent; buyer; guests hidden |
| **Deposit** | Seller; bounds `[1×, 5×]` rent; never ¥0 |
| **Buyer pays** | Rent + handling fee + deposit |

Publishing validation: anti-cheat screenshots; beacon ≥ 38; KD; online window; password ack; schema; geo fallback.

---

## 5. Order lifecycle (Phase 1)

### Statuses (DB)

`pending` → `paid` → `login_pushed` → (`login_pushed_stuck`) → **`asset_verification`** → `active_rental` → `completed` → (`disputed` / `resolved`) → `refunded`  
Also: `cancelled` → `refunded` (only after money executed — Q9).

> **`in_use` (Q7):** zero-width only; not a UI tab. Confirm → immediately `asset_verification`.

### Happy path

1. Create order → `pending` + 15 min reservation.  
2. Real pay webhook → `paid`; seller-ack 30 min; login deadline 1 h from `paid_at`.  
3. Seller acknowledge → `login_pushed`.  
4. Buyer uploads login QR; seller scans via order detail.  
5. Confirm: both parties **or** one party + **15 min** auto-confirm silent side (Q8).  
6. → `asset_verification` (10 min; Option A expiry).  
7. → `active_rental` → grace → overtime tiers (Q10) → `completed`.  
8. Dispute window 3 days → create Disbursements → manager approve (SLA Q14) → execute → `refunded` when buyer refunds done (Q9).

### Critical timers (SSOT)

| Timer | Anchor | Value |
|---|---|---|
| Payment window | `created_at` | +15 min |
| Late webhook grace | `payment_timeout_at` | +5 min |
| Seller acknowledge | `paid_at` | +30 min |
| Login / free-cancel | `paid_at` | +1 h (Q3) |
| Single-side confirm auto | first confirm | +15 min (Q8) |
| Asset verification | `login_confirmed_at` | +10 min |
| Rental expiry (Option A) | `login_confirmed_at` | +10 min + duration |
| Grace | `expires_at` | +10 min |
| Overtime cap | `grace_expires_at` | +60 min (Q10) |
| Login stuck hard stop | `paid_at` | +24 h |
| Dispute window | `expires_at` | +3 days |

### Cancel / refund matrix

| Situation | Outcome |
|---|---|
| Unpaid cancel / timeout | No money; release reservation |
| Free cancel: `now < paid_at + 1h` in `paid` / `login_pushed` / `login_pushed_stuck` | Full refund rent + fee + deposit |
| Seller never acks by login deadline | Full refund; seller flagged |
| Buyer no-show after ack, cancel after free window or +24 h | Rent net commission + deposit → seller; fee retained |
| Cancel during `asset_verification` | **Always full refund** (Q4) |
| Asset mismatch confirmed | Full refund |
| Buyer cancel during `active_rental` | Forfeit rent net commission + deposit → seller; fee retained |
| Damage dispute | Manager decision |
| **Admin force-cancel** | Path from **reason enum** (Q17) — see §5.5 |

### Caps

- Max 2 active orders (paid…active_rental inclusive of verification).  
- Max 1 `pending`.  
- No order on own listing.

### 5.1 Login QR relay (Q2)

Order-scoped `LoginQrAsset`; buyer upload via signed URL; seller reads on order detail; replace allowed; no chat.

### 5.2 Dual / auto confirm (Q8)

One-sided confirm starts 15 min deadline; on fire, system auto-confirms silent party; audit `actor=system`. Notify silent party; manager force-cancel remains available.

### 5.3 `refunded` (Q9)

Only after buyer-bound refund Disbursements are **approved and gateway-executed** (or offline refund completed by manager). Until then: `cancelled` / `completed` / `resolved` + “退款处理中” from Disbursement state.

### 5.4 Overtime tiers (Q10)

| Overtime elapsed | Cumulative deposit deduction |
|---|---|
| 0–10 min | 10% |
| 11–30 min | 30% |
| 31–60 min | 100% |
| Cap | 60 min or deposit exhausted → force `completed`; alert reclaim |

### 5.5 Admin force-cancel reason map (Q17)

`POST /api/v1/admin/orders/{id}/force-cancel/` requires `reason` ∈ enum below. **Fixed map** — no free-text-only path; optional `notes` free text for audit only (does not change money path).

| `reason` code | Money path | Notes |
|---|---|---|
| `buyer_fault` | Forfeit: rent **net commission** + deposit → seller; handling fee retained | e.g. abuse, no-return after guidance |
| `seller_fault` | **Full refund** rent + fee + deposit to buyer | e.g. wrong account, no-show beyond auto path, misrepresentation |
| `mutual_agree` | **Full refund** to buyer | Both parties consented offline; manager records |
| `platform_error` | **Full refund** to buyer | Bug, double-charge, bad state |
| `safety_fraud` | **Full refund** to buyer + flag both parties / freeze withdraw as applicable | Fraud, ToS, safety |
| `other` | **Not allowed alone** | Must not be used; rejected with 422 — use a specific code. *(If you later need a true other, require second manager + explicit path fields; Phase 1 ships without open-ended money.)* |

Valid from any non-terminal state → `cancelled` (then `refunded` after execute per Q9). Always `AdminAuditLog` with reason + notes + actor.

---

## 6. Payments & disbursements (Phase 1)

### Gateways (Q1)

| Gateway | Model |
|---|---|
| Alipay H5 | Prefer freeze; fallback charge-and-refund |
| WeChat Pay H5 | Charge-and-refund |

Refund cliffs: WeChat ~180d; Alipay charge-refund default ~365d → offline flag.

### Money model (Q5, Q6, Q9)

- All gateway-moving and seller-wallet-credit Disbursements: **manager approve then execute**.  
- Forfeit rent to seller: **`rent × (1 − commission)`**.  
- Withdraw: sole seller egress; **SMS re-verify**; **cumulative withdraw > ¥1000 requires passed 二要素 KYC** (Q13).

### Disbursement types

`deposit_refund`, `seller_payout`, `rent_refund`, `handling_fee_refund`, `handling_fee_retained`, `cancellation_payout_to_seller`, `deposit_deduction_to_seller` (creator ≠ approver).

### Ops SLA (Q14)

See §1 metrics. Queue dashboards should show age, type, and SLA breach.

---

## 7. Auth, security, KYC, uploads

### Auth

- JWT Bearer; refresh rotation; server-side revocation.  
- SMS rate limits; password set/change/reset.  
- **WeChat OAuth `state` (Q16):** cryptographically random; stored in **Redis (prod) / cache (dev)** with TTL 5–10 min; **single-use**; bound to **browser session cookie** (or equivalent server session id) — **not client IP**. OAuth `code` single-use within 5 min.

### KYC (Q13)

- `POST /users/me/verify-identity/` submits `real_name` + `id_card_number`.  
- Backend calls **third-party 二要素** API; on match → `id_verified=True` + timestamp; on mismatch → 422, do not set verified.  
- ID number encrypted at rest (AES-GCM + KMS in prod).  
- **Withdraw** with cumulative amount > ¥1000 requires `id_verified`.  
- Provider choice (e.g. Alibaba Cloud / Tencent / dedicated KYC) is an implementation binding; interface behind `KycService`.

### Uploads & webhooks

- Signed URL PUT; magic-byte + MIME/size (avatar, listing, **login_qr**, dispute).  
- Webhooks: signature, IP allowlist, timestamp window, idempotent `external_transaction_id`.

### Legal / beta (Q15)

- **Private beta** allowed with clear **ToS + risk disclaimer** at signup and checkout: platform is not the game publisher; account rental may violate game ToS; users accept risk.  
- **Geo:** China H5 primary.  
- **Public scale / marketing** deferred until formal legal review. Engineering may run production merchants for invited beta users under this posture.

---

## 8. API surface (Phase 1)

| Group | Endpoints (conceptual) |
|---|---|
| Auth | wechat-login, sms send/verify, token refresh, logout, revoke-all, me |
| Users | profile, password, verify-identity (二要素), favorites, orders, wallet, withdraw, data-export/erasure |
| Catalog | games, service-types, game×service config |
| Listings | public list/detail; seller create/update/lifecycle/my |
| Orders | create, detail, acknowledge, upload-login-qr, confirm-login, report-asset-mismatch, report-damage, confirm-no-damage, cancel, seller-cancel, call-seller |
| Payments | wechat/alipay notify, payment status |
| Uploads | sign |
| Manager | listing approve/reject, force-cancel (**reason enum**), disbursements, analytics |

### Manager path aliasing (Q11)

| Role | Path |
|---|---|
| **Canonical** | `/api/v1/admin/...` |
| **Alias** | `/api/v1/dashboard/...` → **same views** (include same urlpatterns twice or thin redirect/re-export) |

OpenAPI documents **canonical** `/admin/` as primary; alias listed as deprecated-synonym or dual. Clients may use either; no behavior fork.

**Conventions:** `/api/v1/`; error envelope; `Idempotency-Key` (stored in **platform.IdempotencyKey**); pagination.

**No Phase 1:** `/ws/...`, chat, CS status.

---

## 9. Async & ops

- Celery Beat: payment timeout, reservation sweep, seller ack / login deadlines, single-confirm auto, asset verify end, rental expiry, overtime, dispute window, notifications, retention, **disbursement SLA age alerts**.  
- Timers re-check DB timestamps.  
- Flags: pay gateways, maintenance, disbursement kill switch, `login.single_confirm_auto_minutes`, overtime max.  
- Alerts: webhook failures; disbursement backlog per Q14; Celery beat heartbeat.

---

## 10. Architecture & stack

### Apps (Phase 1)

```
users, catalog, listings, orders, payments, platform, dashboard (manager API only), services/rental
```

- **`platform`:** IdempotencyKey, AdminAuditLog, NotificationLog, FeatureFlag, retention helpers.  
- **`dashboard`:** thin manager HTTP layer; **no second money implementation** — delegates to orders/payments services; URLs mounted at both `/admin/` and `/dashboard/`.  
- Login QR on orders/rental — not chat.  
- No chat/cs apps.

### Stack pin (Q12)

| Component | Version / choice |
|---|---|
| Python | **3.13 only** (CI + prod; no 3.12 matrix) |
| Django | **6.0.x** |
| DRF / Celery | Current stable compatible with above |
| DB | PostgreSQL prod; SQLite dev/CI allowed |
| Cache/broker | Redis prod |
| Media | OSS prod; local dev |

---

## 11. Testing (Phase 1 bar)

| Layer | Bar |
|---|---|
| Unit | Pricing, FSM edges §5, force-cancel reason map, forfeit net commission, overtime tiers, auto-confirm |
| Integration | OAuth state single-use (session-bound), KYC mock provider pass/fail, QR upload, pay webhook idempotency, approve→execute→`refunded`, dual `/admin` and `/dashboard` parity |
| Contract | OpenAPI |
| CI | Python **3.13**, Django **6.0.x**, SQLite + PostgreSQL if available |

---

## 12. Decisions summary (Q1–Q18)

### Product / money

| ID | Decision |
|---|---|
| **Q1** | Real WeChat Pay + Alipay H5 in Phase 1 |
| **Q2** | In-app QR relay (order-scoped; no chat) |
| **Q3** | Free cancel = full 1 h from `paid_at` |
| **Q4** | Cancel in asset_verification → always full refund |
| **Q5** | All money-moving Disbursements manager-approved |
| **Q6** | Forfeit rent net of commission |
| **Q7** | `in_use` zero-width → `asset_verification` |
| **Q8** | Auto-confirm silent party after **15 min** |
| **Q9** | `refunded` only after money executed |
| **Q10** | Overtime 10% / 30% / 100%; 60 min cap |

### Platform / compliance

| ID | Decision |
|---|---|
| **Q11** | Canonical `/api/v1/admin/*` + alias `/api/v1/dashboard/*` (same views) |
| **Q12** | Python **3.13** + Django **6.0.x** only |
| **Q13** | Third-party **二要素** KYC; required for cumulative withdraw > ¥1000 |
| **Q14** | Business-hours SLA: free-cancel p95 ≤ 4h; disputes ≤ 1 day; backlog alerts |
| **Q15** | Acknowledge risk; **private beta** + ToS/disclaimer; legal before public scale |
| **Q16** | OAuth `state` in server cache, single-use, **session-bound** (not IP) |
| **Q17** | Fixed force-cancel **reason → money** enum (see §5.5) |
| **Q18** | **IdempotencyKey** only in **`platform`** app |

---

## 13. Decision log

| Date | ID | Decision | Rationale |
|---|---|---|---|
| 2026-07-13 | Q1 | Real WeChat + Alipay | Live rails for Phase 1 |
| 2026-07-13 | Q2 | In-app QR without chat | Login UX without Channels |
| 2026-07-13 | Q3 | Free cancel full 1h from paid_at | Buyer protection |
| 2026-07-13 | Q4 | Full refund in asset_verification | Walk-away after seeing account |
| 2026-07-13 | Q5 | All-manual disbursements | Financial control |
| 2026-07-13 | Q6 | Forfeit rent net commission | Consistent take-rate |
| 2026-07-13 | Q7 | No visible in_use | Simpler FSM/UI |
| 2026-07-13 | Q8 | Auto-confirm 15 min | No CS dual-confirm deadlock |
| 2026-07-13 | Q9 | refunded = money executed | Honest status |
| 2026-07-13 | Q10 | 3-tier overtime defaults | Launch-ready numbers |
| 2026-07-13 | Q11 | /admin canonical + /dashboard alias | Compat with both PRD trees |
| 2026-07-13 | Q12 | Py 3.13 + Django 6.0 only | Single runtime matrix |
| 2026-07-13 | Q13 | 二要素 third-party KYC | Real-pay trust for withdraw |
| 2026-07-13 | Q14 | Business-hours refund SLAs | Ops realism under Q5 |
| 2026-07-13 | Q15 | Private beta + disclaimer | Proceed without blocking eng |
| 2026-07-13 | Q16 | Session-bound OAuth state | Avoid mobile IP breakage |
| 2026-07-13 | Q17 | Fixed force-cancel enum map | Deterministic money paths |
| 2026-07-13 | Q18 | IdempotencyKey in platform | Single cross-cutting store |

---

## 14. Implementation slices

1. Skeleton — settings split, apps, common, pagination, errors; **platform.IdempotencyKey**  
2. Users / auth — SMS, WeChat (**session state**), JWT  
3. KYC service — provider adapter + verify-identity  
4. Catalog seed — 三角洲 × rental + pricing tests  
5. Listings  
6. Orders FSM + LoginQrAsset + confirm/auto-confirm  
7. Payments — real gateways + webhooks + reservation  
8. Timers — all deadlines + overtime  
9. Disbursements + wallet + withdraw (KYC gate) + force-cancel enum  
10. Notifications  
11. Manager API dual mount `/admin` + `/dashboard` + Django Admin  
12. Hardening — rate limits, audit, SLA alerts, ToS flags at signup payload  

---

## 15. Overrides vs full `backend.md`

When implementing Phase 1, prefer this doc over full PRD for:

| Topic | Full PRD tendency | Phase-1 slim |
|---|---|---|
| Login QR | Deferred / out-of-band (§17) | **In scope** |
| OAuth state | IP-bound (FR-110) | **Session-bound** |
| Manager paths | Mixed admin vs dashboard | **Both, admin canonical** |
| IdempotencyKey | Listed under users and platform | **platform only** |
| CI Python | 3.12 + 3.13 | **3.13 only** |
| `in_use` | Visible state | **Zero-width** |
| Forfeit commission | Ambiguous | **Net of commission** |
| `refunded` timing | Mixed create vs execute | **Execute only** |

---

## 16. Done — next engineering step

All product, money, and platform questions for Phase 1 are locked. Suggested next move:

1. Scaffold the Django project per §10 / §14 slice 1, **or**  
2. Reconcile `backend.md` header + §17 with this Accepted slim PRD, **or**  
3. Draft OpenAPI stubs from §8.

Say which you want to do next.
