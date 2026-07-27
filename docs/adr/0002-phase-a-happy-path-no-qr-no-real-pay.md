# 0002. Phase A happy path: list → order → fake pay → dual confirm login → complete

## Status

Accepted

## Context

We need the smallest vertical slice that still proves “game account rental,” without rebuilding the full marketplace from older PRDs.

## Decision

Phase A implements only:

Seller creates Listing → Listing becomes orderable → Buyer places Order → system records **paid** via simulation → Buyer and Seller each **confirm login** (buttons only) → Order **completes** (timer or explicit complete).

Explicitly **out of Phase A**: in-app QR relay, real WeChat/Alipay, chat/WebSocket, CS.

## Consequences

- PRD and code for Phase A stay thin; QR and real pay are Phase B candidates.
- Login coordination while testing may be offline (WeChat/phone); the product only records confirmations.
