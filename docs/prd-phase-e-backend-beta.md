# PRD — Phase E: Backend private-beta / production rails

| Field | Detail |
|---|---|
| Version | 1.1 |
| Date | 2026-07-31 |
| Status | **Implemented (Phase E tickets 01–04)** |
| Builds on | Phases A–D + Settlement / deadline policy / login QR polish |
| Glossary | [CONTEXT.md](../CONTEXT.md), [GLOSSARY.md](../GLOSSARY.md) |
| Surfaces | **API + Django Admin.** Thin React client is a **test harness only**, not product UI. |
| Test seam | **HTTP API only** (DRF endpoints under settings overrides) |

---

## Problem Statement

The marketplace backend can already run a full Fake-money account rental lifecycle (place Order, Payment, seller acknowledge, login QR, confirm login, complete, Settlement Disbursements). What it cannot do safely is act like a small **backend private beta**: configuration still looks like a Learning MVP (insecure defaults, open password self-register, Fake payment success path not tightly tied to the active gateway), and Manager / timer ops are under-documented.

Product identity is **not** a classic registration product. Buyers and Sellers are expected to sign in later via **SMS** or **WeChat scan/OAuth** (both still placeholders). Today’s username/password + JWT register exists only so developers and tests can obtain a User. Treating “invite gate on registration” as product work would build the wrong thing.

Managers already operate through Django Admin; that stays. The thin frontend is not the beta surface.

---

## Solution

Harden **API + Admin** for an API-only private beta on Fake (or future sandbox) money:

1. **Environment profiles** for beta/production: secrets and hosts from environment, `DEBUG` off, explicit payment gateway, media/static and Celery/Redis expectations documented.
2. **Dev-auth posture:** keep password register + JWT as an optional **dev/test identity shim**; turn open self-register **off** in beta/production via settings; seed Users through Admin / superuser / commands when register is closed.
3. **Gateway safety:** Fake payment success webhook only works when the configured payment gateway is Fake (and existing secret rules still apply).
4. **Manager playbook:** written Admin checklist for approve Listing, force-cancel Order with reason, start rental, execute/reject Disbursements, stuck-order matrix.
5. **Timer ops documented:** Celery worker + Beat + Redis (or explicit tradeoff of check-on-read only).

No product SMS/WeChat login, no invite-code product, no live WeChat Pay/Alipay merchant traffic, no React product work in this phase.

---

## User Stories

### Operators / platform

1. As a **deployer**, I want beta/production settings to refuse insecure defaults, so that a hosted API is not running Learning-MVP secrets by accident.
2. As a **deployer**, I want secrets (`SECRET_KEY`, webhook secrets, DB URL if any) to come from the environment, so that they never ship in the repo.
3. As a **deployer**, I want `DEBUG` false in beta/production, so that stack traces and browsable APIs are not public.
4. As a **deployer**, I want `ALLOWED_HOSTS` required in beta/production, so that host-header abuse is reduced.
5. As a **deployer**, I want `PAYMENT_GATEWAY` explicit in configuration, so that Fake vs real rails is never ambiguous.
6. As a **deployer**, I want a documented env template, so that I know which variables to set before boot.
7. As a **deployer**, I want media and static file behavior documented for beta, so that login QR uploads work on a hosted box.
8. As a **deployer**, I want Celery broker/result URLs configurable, so that timer workers can reach Redis.
9. As a **deployer**, I want Beat schedules for Order deadline tasks documented, so that seller-ack, login, auto-confirm, asset verification, and reservation sweeps run on purpose.
10. As a **deployer**, I want a clear note if we run beta without Beat (check-on-read only), so that we accept delayed timer side effects knowingly.
11. As a **deployer**, I want an API-only runbook (migrate, seed catalog, superuser, runserver/gunicorn, worker, beat), so that I can stand up beta without a product frontend.
12. As a **deployer**, I want health endpoint behavior unchanged and documented, so that load balancers can probe the API.

### Identity (dev shim — not product registration)

13. As a **developer**, I want username/password register available in local and test settings, so that pytest and smoke scripts can create Users.
14. As a **developer**, I want JWT obtain/refresh to keep working for the password shim, so that API clients can authenticate in tests.
15. As a **Manager**, I want open self-register **disabled** in beta/production settings, so that strangers cannot mint Users on a private beta API.
16. As a **Manager**, I want to create or activate Users in Admin (or via superuser/command) when register is off, so that invited beta participants still get accounts without a product registration flow.
17. As a **developer**, I want docs to state that password register is a **dev/test identity shim**, so that nobody designs invite codes as product registration.
18. As a **product owner**, I want SMS login left out of this phase, so that we do not fake product auth.
19. As a **product owner**, I want WeChat scan/OAuth login left out of this phase, so that placeholders stay placeholders until a real auth phase.
20. As a **developer**, I want existing auth tests to keep passing under local/test settings where open register stays on, so that the suite does not break.

### Money / gateway safety

21. As a **Manager**, I want the Fake payment success path usable only when the active gateway is Fake, so that a misconfigured “wechat/alipay” deploy cannot be paid via Fake webhook.
22. As a **developer**, I want Fake webhook secret rules preserved (required secret when configured; open stub only where intentionally empty in tests), so that Phase B behavior is not regressed in local/test.
23. As a **developer**, I want legacy one-shot pay to remain disabled by default outside local/test, so that checkout stays payments-create + webhook.
24. As a **Buyer** (API client), I want create-payment to keep working under Fake for pending Orders, so that beta money-in still works.
25. As a **Manager**, I want Settlement execute/reject to remain Admin-driven, so that money-out still needs human approval.
26. As a **developer**, I want docs to say live WeChat/Alipay adapters are a later phase, so that Phase E does not expand into merchant integration.

### Manager operations

27. As a **Manager**, I want a written playbook for approving or rejecting Listings, so that supply reaches `active` consistently.
28. As a **Manager**, I want a written playbook for force-cancelling an Order with a **force-cancel reason**, so that Settlement recipes stay deterministic.
29. As a **Manager**, I want the playbook to state that reason `other` is rejected, so that money paths are never ambiguous.
30. As a **Manager**, I want a written playbook for starting rental from asset verification when needed, so that stuck verification can be unblocked.
31. As a **Manager**, I want a written playbook for approving and executing Disbursements, so that deposit refunds and seller payouts complete and Order can become `refunded` honestly.
32. As a **Manager**, I want a written playbook for rejecting a Disbursement with reason, so that bad money-out intents are stopped.
33. As a **Manager**, I want a stuck-order matrix (paid no ack, login stuck, verification stuck, completed awaiting disbursement), so that I know which Admin action or timer applies.
34. As a **Manager**, I want the playbook to reference domain terms (Listing, Order, Payment, Disbursement, Settlement recipe), so that language matches GLOSSARY.
35. As a **Manager**, I want Admin to remain the only Manager surface this phase, so that we do not build a Manager SPA.

### Domain / rental (no behavior change required unless hardening touches them)

36. As a **Seller**, I want existing place-listing and Order fulfillment APIs unchanged, so that Phase E is rails not a new FSM.
37. As a **Buyer**, I want existing Order pay, QR, confirm-login, and mismatch APIs unchanged, so that rental lifecycle stays Phase C.
38. As a **developer**, I want deadline policy and Settlement modules untouched unless a safety bug appears, so that Phase E stays scoped to ops rails.

### Documentation & harness

39. As a **developer**, I want README to describe API-only private beta, so that onboarding does not center the React app as product.
40. As a **developer**, I want the React app labeled as a test harness, so that scope creep into frontend polish is avoided.
41. As a **developer**, I want OpenAPI/docs links still valid under beta settings (or intentionally locked down and documented), so that API consumers know the contract.
42. As a **developer**, I want smoke path instructions that use Admin-seeded users when open register is off, so that beta smoke does not depend on public register.

### Safety / abuse (light)

43. As a **deployer**, I want Fake webhook to fail closed when gateway is not Fake, so that accidental production misconfig cannot simulate pay.
44. As a **deployer**, I want open register fail closed in beta settings, so that the default beta posture is private.
45. As a **developer**, I want local settings to keep open register and Fake convenience flags for day-to-day work, so that developer experience does not collapse.

---

## Implementation Decisions

1. **Primary product surface for this phase:** Django REST API + Django Admin. Thin React remains optional smoke only.
2. **Settings profiles:** Add a beta/production-oriented settings module that imports shared base configuration and sets fail-closed defaults (`DEBUG` false, open register false, legacy one-shot pay false). Local and test keep developer-friendly overrides.
3. **Secrets:** `SECRET_KEY` and sensitive payment/webhook values must be supplied via environment in beta/production; Learning-MVP hardcoded secret must not be the beta default.
4. **Open registration flag:** A single boolean setting (e.g. allow open registration) controls whether the password register endpoint accepts creates. Default **true** in local/test; **false** in beta/production.
5. **Register endpoint behavior when closed:** Return a clear client error (not found or forbidden — pick one and keep consistent) without creating a User. Do not add invite codes.
6. **User provisioning when register is closed:** Managers use Django Admin / createsuperuser / existing management patterns. No new invite product.
7. **Auth product boundary:** SMS and WeChat OAuth remain out of scope; document as future product auth. Password+JWT is explicitly a dev/test shim in README and PRD.
8. **Fake gateway guard:** Fake payment success webhook must refuse to mark payments succeeded when the configured payment gateway is not Fake. Secret header rules from Phase B remain when gateway is Fake.
9. **Settlement and Order lifecycle:** No intentional FSM or Settlement recipe changes in this phase.
10. **Celery:** Keep existing Beat schedule entries for deadline and reservation tasks; document worker + Beat + Redis requirements. No new timer rules.
11. **Manager playbook:** New docs page (domain language) covering Listing review, Order force-cancel + reason → Settlement recipe, start rental, Disbursement execute/reject, stuck matrix. Prefer docs over Admin code changes unless an action is missing or unsafe.
12. **Database:** SQLite may remain acceptable for a tiny beta if documented; PostgreSQL optional note — no forced migration in this phase unless deploy requires it.
13. **Schema/migrations:** No domain model migrations required for the core of this phase (settings + endpoint guards + docs). Avoid User profile schema work for SMS/WeChat.
14. **API contracts unchanged** for rental and checkout paths; only register and Fake webhook error cases gain stricter behavior under beta settings.
15. **Ubiquitous language:** Use Manager (not “Admin” as role), Payment vs Settlement vs Disbursement, force-cancel reason vs Settlement recipe, Listing statuses vs Order `active_rental`.

---

## Testing Decisions

### What good tests look like

- Test **external HTTP behavior** under settings overrides, not private helpers or import graphs.
- Prefer one primary seam: **DRF APIClient** against real URLs (same style as existing auth and payments tests).
- Do not assert Celery Beat dict keys or settings file string contents as the main suite.
- Do not build frontend tests for this phase.

### Primary seam (agreed)

**HTTP API only**

1. **Password register**
   - Open register enabled → create User returns success (existing behavior).
   - Open register disabled → no User created; clear error status.
2. **Fake payment webhook**
   - `PAYMENT_GATEWAY=fake` (+ secret rules as today) → can mark Fake payment succeeded.
   - `PAYMENT_GATEWAY` not fake → webhook does not succeed the payment (error status).
3. **Regression:** JWT login and `me` still work for Users created via ORM/shim when register is open in test settings.

### Modules exercised via that seam

- Users auth HTTP adapter (register gate).
- Payments Fake webhook HTTP adapter (gateway guard).
- Settings overrides only as test fixtures (`override_settings`), not as a second test pyramid.

### Prior art

- Auth suite for register/token/me.
- Payments checkout / fake webhook tests and provider placeholder tests.
- Gateway “not configured” style assertions for WeChat/Alipay stubs.

### Not required this phase

- Deploy smoke against real Redis in CI.
- Load/performance tests.
- Admin browser tests for the playbook (docs only).

---

## Out of Scope

- Product **SMS login** and **WeChat scan/OAuth** implementation.
- Invite codes, allowlists, or any product “registration procedure.”
- Live **WeChat Pay** / **Alipay** merchant adapters and production traffic.
- Seller **withdraw**, KYC, face ID.
- Chat, CS, WebSockets, notifications product.
- Manager SPA / dashboard API product.
- React feature work or treating the thin client as private-beta UI.
- Listing occupancy deep module, Order lifecycle facade rewrite, catalog publish ownership rewrite (architecture debt for a later phase unless a blocking bug appears).
- Companion / non-rental Order FSMs.
- Changing Settlement recipes or force-cancel reason enums.

---

## Further Notes

- Phase naming: **E = backend private-beta / production rails**, not “frontend beta,” not “live money.” Live money is a later phase once merchant keys and gateway adapters exist.
- Password register open in tests preserves the existing suite; beta settings close it by default.
- Manager playbook should cross-link GLOSSARY force-cancel reason → Settlement recipe table.
- If a single boolean for open register is too blunt later, replace it in an auth product phase — do not expand Phase E into SMS/WeChat.
- Issue triage: implement from this PRD; keep diffs small (settings, two HTTP guards, docs, a few API tests).
