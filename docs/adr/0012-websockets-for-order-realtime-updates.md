# 0012. WebSockets for Real-Time Order Lifecycle Updates

- **Status**: Accepted
- **Date**: 2026-07-30

## Context

`CONTEXT.md` originally recommended avoiding WebSockets in early phases in favor of HTTP polling (`poll/refresh only`). However, as the user order lifecycle matured (with multi-step transitions: buyer payment, seller acknowledgement, QR login upload, asset verification 10-minute window, and active rental countdowns), real-time responsiveness became a critical user experience requirement for PC desktop users.

## Decision

We will use WebSockets for order lifecycle real-time state synchronization between the backend and the PC React frontend.

1. **Backend**: Provide a WebSocket endpoint (e.g. `ws://<host>/ws/orders/<order_id>/`) requiring JWT authentication on connection handshake. Broadcast order state transitions (FSM events) to connected buyer/seller clients.
2. **Frontend**: The React client will establish a WebSocket connection on the Order Lifecycle Console page (`/orders/:id`), updating TanStack Query cache automatically upon receiving WebSocket events, while maintaining a fallback polling mechanism if the WS connection drops.

## Consequences

- **Pros**: Immediate UI state updates for buyers and sellers without delay; reduced HTTP request volume during active rental sessions.
- **Cons**: Requires WebSocket infrastructure (e.g. Django Channels + ASGI server / Redis channel layer) and client-side reconnect/heartbeat logic.
