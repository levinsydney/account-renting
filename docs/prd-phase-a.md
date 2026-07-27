# PRD — Phase A: Learning MVP

| Field | Detail |
|---|---|
| Version | 1.0 |
| Date | 2026-07-13 |
| Status | **Accepted** (from grilling session) |
| Glossary | [CONTEXT.md](../CONTEXT.md) |
| Decisions | [docs/adr/](./adr/) |
| Explicitly not | [backend.md](../backend.md), [backend-phase1.md](../backend-phase1.md) — reference only; this file wins for Phase A |

---

## 1. Goal

Ship a **Learning MVP**: prove game-account **rental** end-to-end with **simulated payment**, thin lifecycle, and data-driven catalog.

**Later (Phase B, not this PRD):** private beta with real/sandbox payments, deposit hold/refund, richer rules.

### In scope

- Django + DRF API; Manager via **Django Admin**
- Catalog: Game × Service type (M:N), Manager CRUD in Admin
- Listing → Manager approve → Order → sim pay → dual confirm login → auto-complete
- Rent + deposit as **amounts only** (no real money movement)
- **Personal** REST summary for the logged-in user (“我的”); **Dashboard** REST (optional) = Manager system monitor only

### Out of scope

- Real WeChat/Alipay, disbursements, commission, handling fee engine  
- Dynamic listing attribute schema / schema builder  
- In-app QR, chat, WebSocket, CS role  
- Multiple service **behaviors** (only **account rental** runs)  
- Free-cancel / forfeit / overtime / dispute matrices  

---

## 2. People

| Role | Who | Phase A does |
|---|---|---|
| **User** | Logged-in person | May act as Seller and/or Buyer |
| **Seller** | User with listings | Create listings; confirm login on orders |
| **Buyer** | User placing orders | Create order; sim pay; confirm login; cancel if pending |
| **Manager** | Staff | Django Admin: approve listings, catalog CRUD, force-cancel orders |
| **CS** | — | Not in Phase A |

Guests are not a special product role; unauthenticated browse is optional (if implemented: active listings only, same prices).

---

## 3. Domain (short)

See **CONTEXT.md** for definitions. Summary:

- **Game** — e.g. 三角洲行动 (data)  
- **Service type** — e.g. account rental (data)  
- **Game–service offering** — M:N cell; Listing points at one offering  
- **Listing** — seller offer; fixed fields only  
- **Order** — one listing; statuses below  
- **Rent / deposit** — ¥ amounts; sim pay total = rent + deposit  
- **Rental duration** — whole days on listing, copied to order  

---

## 4. Happy path

1. Manager seeds/ensures offering: **三角洲行动 × account rental** (Admin).  
2. Seller creates **Listing** (pending_review).  
3. Manager **approves** → Listing **active**.  
4. Buyer creates **Order** → **pending** (unpaid). Several Buyers may have pending on same Listing.  
5. Buyer **simulated pay** → Order **paid**; Listing → **rented**; **other pendings on that Listing auto-cancelled**; set `ends_at = paid_at + rental_days`.  
6. Buyer and Seller each **confirm login** (buttons only; offline game login OK).  
7. When both confirmed → Order **active**.  
8. When `ends_at` passes → Order **completed**; Listing can return to **active** (if still approved).  

---

## 5. Statuses & rules

### 5.1 Listing

| Status | Meaning |
|---|---|
| `pending_review` | Submitted; not orderable |
| `active` | Manager-approved; orderable |
| `rented` | A paid/active Order holds the account |
| `rejected` | Manager rejected (optional but supported) |
| `archived` | Off market (optional; Seller or Manager) |

**Rules**

- Create → always `pending_review`.  
- Only Manager: `pending_review` → `active` or `rejected`.  
- On first sim pay for an Order: Listing → `rented`.  
- On Order `completed` or Manager force-cancel of the holding Order: Listing → `active` again (if not archived/rejected).  

### 5.2 Order

| Status | Meaning |
|---|---|
| `pending` | Placed; unpaid |
| `paid` | Sim payment recorded; waiting dual login confirm |
| `active` | Both confirmed login |
| `completed` | Timer ended (`ends_at`) |
| `cancelled` | Stopped without completion |

**Transitions (allowed)**

| From | To | Who / what |
|---|---|---|
| — | `pending` | Buyer creates Order on **active** Listing |
| `pending` | `paid` | Buyer sim-pay; must win race (Listing not already rented) |
| `pending` | `cancelled` | Buyer cancel; or auto-cancel when another Order on same Listing is paid |
| `paid` | `active` | Both Buyer and Seller confirmed login |
| `paid` or `active` | `cancelled` | **Manager** force-cancel only |
| `active` | `completed` | System when `now >= ends_at` |

**Money (Phase A)**

- No gateway. Sim pay sets status + timestamps only.  
- No refund/forfeit/disbursement.  

**Concurrency**

- Many `pending` Orders per Listing OK.  
- First successful sim-pay wins; auto-cancel sibling pendings.  

**Clock**

- `ends_at` set at **paid** = `paid_at + rental_days` (days = 24h × N, define as calendar days or 24h slices in impl; default **24h × rental_days** from `paid_at`).  

**Login confirm**

- Two booleans/timestamps: buyer_confirmed_at, seller_confirmed_at.  
- Both required → `active`. No auto-confirm in Phase A.  

---

## 6. Catalog & listing fields

### 6.1 Catalog (Manager Admin CRUD)

| Model | Manager can |
|---|---|
| Game | Create, edit, disable |
| ServiceType | Create, edit, disable (seed: `account_rental`) |
| Offering (Game × ServiceType) | Link/unlink, enable/disable |

**Phase A code only implements Order flow for `account_rental`.**  
Other service types may exist as rows but must not be selectable for new Listings until a later phase (or Admin only seeds rental).

**Seed (data files, not per-game packages):**

```text
apps/catalog/fixtures/
  delta_force.json    # Game 三角洲行动 + account_rental + Offering (and any defaults)
  # csgo.json         # later: another Game + Offerings — still no apps/catalog/games/CSGO/
```

- Load with `manage.py loaddata delta_force` (or a small bootstrap command).  
- **One fixture file per game is fine** for readability; it still only creates **rows**, not Python packages.  
- Phase A minimum: `delta_force.json` with one Game + service type `account_rental` + one active Offering.  
- Manager can still CRUD further games/offerings in Admin after seed.

### 6.2 Listing fields (fixed — no dynamic schema)

| Field | Notes |
|---|---|
| offering | FK → Game–service offering (must be active; service type account_rental) |
| title | string |
| description | text |
| rent | decimal ¥ > 0 |
| deposit | decimal ¥ ≥ 0 |
| rental_days | integer ≥ 1 |
| seller | FK → User (from auth) |
| status | see above |

No per-game attribute JSON engine in Phase A.

---

## 7. API surface (minimal)

Base: `/api/v1/`. Auth: session or JWT (pick one in impl; JWT preferred if separate H5). JSON.

### Auth / user

- Register/login as needed for MVP (phone+SMS stub or simple username — impl choice; document in README)  
- `GET /api/v1/me/` — current user  

### Catalog (read)

- `GET /api/v1/games/`  
- `GET /api/v1/service-types/`  
- `GET /api/v1/offerings/` — active offerings only for Sellers creating listings  

### Listings

- `GET /api/v1/listings/` — active (and optionally rented for display)  
- `GET /api/v1/listings/{id}/`  
- `POST /api/v1/listings/` — Seller; creates `pending_review`  
- `GET /api/v1/listings/mine/` — Seller’s listings  

Listing approve/reject: **Django Admin only** in Phase A (no manager REST required).

### Orders

- `POST /api/v1/orders/` — Buyer; body: `listing_id`  
- `GET /api/v1/orders/mine/` — as buyer and/or seller (filter)  
- `GET /api/v1/orders/{id}/`  
- `POST /api/v1/orders/{id}/pay/` — Buyer; **simulated pay**  
- `POST /api/v1/orders/{id}/confirm-login/` — Buyer or Seller (idempotent for self)  
- `POST /api/v1/orders/{id}/cancel/` — Buyer; only if `pending`  

Manager force-cancel: **Django Admin** in Phase A.

### Personal (logged-in User — not “dashboard”)

- `GET /api/v1/personal/summary/` (or `/api/v1/me/summary/`) — **this User only**: active listings count, open orders as buyer/seller, balance placeholder `0` in Phase A  

Word **personal** (or **me**) — never `/dashboard/…` for ordinary users.

### Dashboard (Manager system monitor only)

- `GET /api/v1/dashboard/status/` — **Manager only**: e.g. pending_review listing count, open order counts  
- Phase A may **skip** this API and use **Django Admin** filters instead; if built, it is staff-only  

Clients poll/refresh; **no** WebSocket.

---

## 8. Admin (Manager)

Django Admin must support:

- Users (flag is_manager / staff)  
- Games, Service types, Offerings CRUD  
- Listings: list/filter by status; approve / reject actions  
- Orders: view; force-cancel action  

---

## 9. Tech

| Piece | Choice |
|---|---|
| Language | Python 3.12+ or 3.13 (pin in project) |
| Framework | Django + Django REST Framework |
| DB | SQLite dev OK; PostgreSQL fine if already preferred |
| Async timers | Celery **or** a simple management command / DB check on read for `ends_at` in Phase A (Celery optional if overkill) |
| Real-time | None |

### 9.1 Project layout (logical — not a full file tree)

**Do not** put a file-by-file directory dump in the PRD. That is an implementation detail; the scaffold and README own the exact tree.

**Do** pin **apps / packages** so work doesn’t land in one god-app:

| Package | Responsibility (Phase A) |
|---|---|
| `config/` | Django settings, root URLs, WSGI |
| `apps/users/` | User, auth, “me” |
| `apps/catalog/` | Game, ServiceType, Offering; Admin CRUD; seed |
| `apps/listings/` | Listing + Seller create / public list |
| `apps/orders/` | Order lifecycle, sim pay, confirm-login, cancel, complete |
| `apps/dashboard/` | **Manager-only** system monitor reads (optional in A; no models required) |
| (in `users` or thin app) | **Personal** summary for current User (`/me/…` or `/personal/…`) |
| `common/` (optional) | Pagination, errors, permissions helpers |

**Conventions (best practice, keep light):**

- HTTP in `api/` (views, serializers, urls) per app; **business rules in `services/`** (or a single `services.py`) — not in Admin actions beyond “call service.”
- Manager **writes** (approve listing, force-cancel, catalog) stay in **Django Admin** for Phase A; dashboard app is **reads**.
- One app ≈ one reason to change; don’t invent `chat/` / `payments/` apps until Phase B.

Exact folders (`models.py` vs `models/`) are up to the implementer as long as the **app boundaries** above hold.

---

## 10. Testing bar (Phase A)

- Listing create → Admin approve → visible in list  
- Two pending orders → first pay wins → second pending cancelled  
- Dual confirm → active  
- After `ends_at` → completed (test with short duration or freeze time)  
- Buyer cancel only in pending  

---

## 11. Phase B preview (do not build now)

- Real pay + deposit hold/refund  
- Disbursements / commission  
- Dynamic attributes per offering  
- QR login relay, chat, CS  
- WebSocket dashboard  
- Rich cancel/forfeit/dispute rules  

---

## 12. Implementation order

1. Project skeleton, User, Manager flag  
2. Catalog models + Admin + seed  
3. Listings + Admin approve  
4. Orders pending + cancel  
5. Sim pay + concurrency + ends_at  
6. Confirm login → active  
7. Complete on timer  
8. Personal summary API (`/personal/…` or `/me/summary/`)  
9. Optional Manager dashboard status API (or Admin-only) + README how to run  

---

## 13. Done when

A new developer can run the project, approve a listing in Admin, complete the happy path via API (or minimal client), and understand the system from **this file + CONTEXT.md** alone — without reading `backend.md`.
