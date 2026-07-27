# 0008. Phase B focuses on real payment rails first

## Status

Accepted

## Context

Phase A proved the rental flow with simulated pay. Private beta needs real money movement without reintroducing the entire deferred platform (chat, CS, QR, WebSocket, full dispute matrix).

## Decision

**Phase B primary goal is B-Money:** integrate real (or merchant sandbox) payment rails for order payment and refunds related to the existing rental lifecycle. Chat, CS, in-app QR, WebSocket dashboards, dynamic listing attributes, and multi-service order types remain out of Phase B unless explicitly promoted later.

## Consequences

- Phase B PRD and tickets center on payments, webhooks, refunds, and money safety around the Phase A state machine.
- Product UX beyond money stays largely Phase A unless a thin change is required for pay redirects.

## Addendum — gateways and approval

- **WeChat Pay + Alipay** are the production targets; Phase B implements a **PaymentGateway** interface with a **Fake/Stub** adapter and placeholder modules for WeChat/Alipay (not live merchant calls until configured).
- **Money-out after successful pay** requires **Manager approval** (Disbursement queue). Unpaid cancel remains status-only (no charge).
