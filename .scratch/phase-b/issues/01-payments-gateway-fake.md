# 01 — Payment gateway interface + Fake adapter

**What to build:** A `payments` app (or package) with `PaymentGateway` protocol/ABC: create payment, handle success, refund. **FakePaymentGateway** implements full local flow. Settings/feature flag select provider (`fake` default). No live WeChat/Alipay calls.

**Blocked by:** None (Phase A codebase exists)

**Status:** ready-for-agent

**Spec:** `docs/prd-phase-b.md` §2

- [x] Gateway interface + Fake implementation
- [x] Provider selection via settings/env
- [x] Unit tests for Fake create + refund stubs
