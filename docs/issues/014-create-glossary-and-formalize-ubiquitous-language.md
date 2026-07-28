# Create GLOSSARY.md and formalize DDD Ubiquitous Language workflow

## What to build

Create `GLOSSARY.md` at the repository root linking to and formalizing the project's Ubiquitous Language documented in `CONTEXT.md`.

Define clear Bounded Contexts:
- **Catalog Context**: Games, Service Types, Offerings
- **Listings Context**: Seller listings, approval lifecycle (`pending_review`, `active`, `rented`, `rejected`)
- **Orders Context**: Buyer rental orders, lifecycle (`pending`, `paid`, `active`, `completed`, `cancelled`), `paid_at`, `ends_at`
- **Payments / Settlement Context**: Payment attempts, money-out disbursements (`deposit_refund`, `seller_payout`, `full_refund`)

Document strict naming rules forbidding non-domain aliases (`Customer` -> `User`, `Ad`/`Post` -> `Listing`, `Booking`/`Transaction` -> `Order`, `State`/`Stage` -> `Status`).

## Acceptance criteria

- [ ] `GLOSSARY.md` created at project root documenting Bounded Contexts and Ubiquitous Language definitions
- [ ] Cross-references between `GLOSSARY.md`, `CONTEXT.md`, and `README.md` established
- [ ] Forbidden non-domain term aliases explicitly listed
- [ ] `pytest -q` passes clean

## Blocked by

None - can start immediately
