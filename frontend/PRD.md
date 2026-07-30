# React Frontend PRD — Account Renting Marketplace

## 1. Overview & Scope

### 1.1 Target Audience & Coverage
- **Scope**: End-User Marketplace Web App (PC Web Desktop only for current phase).
- **Target Users**: Logged-in platform users accessing via desktop browsers to browse listings, place rental orders, confirm login access, manage listing publications, and track wallet balances under "我的" (Personal Summary).
- **Form Factor**: PC Web Desktop Optimized (Top Navbar + Wide Content Container / Sidebar layout).
- **Exclusions**: Staff Manager admin operations remain handled via Django Admin / system monitoring endpoints as defined in `CONTEXT.md`. Mobile Web/App views deferred to future phase.

### 1.2 Technology Stack & Architecture
- **Build Tool / Framework**: Vite + React 18+ with TypeScript.
- **Data Fetching & Cache State**: TanStack Query (React Query v5) for server-state synchronization & cache management.
- **Real-Time Push**: WebSockets (`ws://`) for instant order status event streaming (see ADR 0012).
- **Routing**: React Router v6+.
- **Styling**: Tailwind CSS for desktop responsive layouts & components.
- **API Protocol**: REST API integration with Django backend (`/api/v1/`).

---

## 2. Authentication & Session Management

### 2.1 JWT Auth Strategy
- **Authentication Standard**: `rest_framework_simplejwt.authentication.JWTAuthentication`.
- **Token Handling**:
  - `access` token stored in memory/sessionStorage.
  - `refresh` token stored securely for session persistence.
- **API Client Interceptor**:
  - Automatically attaches `Authorization: Bearer <access_token>` to all protected API requests.
  - On receiving `401 Unauthorized`, interceptor triggers silent refresh via `/api/v1/users/token/refresh/`.
  - If refresh fails or token is invalid, user is redirected gracefully to `/login` while preserving their target page route.
  - Passes JWT token during WebSocket handshake for authorized real-time streaming.

---

## 3. PC Web Layout & Route Architecture

### 3.1 Primary PC Web Navigation Layout
- **Global Header (Top Navbar)**: Brand Logo, Game Offering Selector, Marketplace Link, "Create Listing" CTA Button, User Wallet Balance Badge, User Profile Dropdown ("我的" Summary & Logout).
- **Main Container**: Centered 1200px desktop grid container.

### 3.2 Primary PC Route Map
1. `/` — **Game Catalog & Marketplace Feed**:
   - Game filtering tabs (e.g., 三角洲行动).
   - Filter bar: rental price range, rental duration (days), sorting.
   - Listing grid cards displaying title, rent, deposit, rental days, and seller info.
2. `/listings/:id` — **Listing Detail & Checkout Gate**:
   - Comprehensive game account details, pricing breakdown (Rent + Deposit + Handling Fee = Pay Total).
   - "Rent Now" action (creates 15-min `ListingReservation` hold).
3. `/listings/new` — **Seller Listing Publisher**:
   - Form to post a new listing (select offering, set rent, set deposit within 1x–5x rent rules, rental days).
4. `/orders/:id` — **Order Lifecycle & Management Console**:
   - Real-time order progress tracker (Pending -> Paid -> Login Pushed -> Asset Verification -> Active Rental -> Completed/Cancelled/Refunded).
   - Interactive action panels: Payment execution, Seller login acknowledgement, Buyer QR code upload (`LoginQrAsset`), Buyer & Seller login confirmation buttons, 10-minute asset mismatch report button, and `ends_at` countdown timer.
5. `/me` — **Personal Workspace ("我的")**:
   - Top summary cards: Active Listings Count, Open Orders (Buyer), Open Orders (Seller), Wallet Balance.
   - Tabbed tables: "My Buyer Orders", "My Seller Orders", "My Listings".
6. `/login` & `/register` — Auth portal.

---

## 4. Real-Time State Synchronization & WebSockets

### 4.1 WebSocket Connection Strategy
- **Endpoint**: `ws://<host>/ws/orders/<order_id>/`
- **Handshake Authentication**: Authenticated via JWT access token query parameter or WebSocket connection subprotocol header.
- **Event Dispatcher**:
  - `ORDER_STATUS_CHANGED`: Pushes updated status, `paid_at`, `ends_at`, or `executed_at` timestamps directly to the client.
  - Automatically updates TanStack Query cache (`queryClient.setQueryData(['order', orderId], updatedOrder)`).
- **Resilience & Fallback**:
  - Automatic exponential backoff reconnection on socket disconnect.
  - Fallback HTTP polling (every 10s) activated if WebSocket connection fails to establish.

---

## 5. UI Design System & Aesthetic Theme

### 5.1 Design System Foundations
- **Component Architecture**: Shadcn UI (Tailwind CSS + Radix UI primitives) with Lucide React icons.
- **Color Palette (Refreshing Light Theme)**:
  - **Background**: Pure white (`#FFFFFF`) / Light ice-blue background (`#F8FAFC`).
  - **Primary Accent**: Refreshing teal/emerald (`#0D9488` / `#10B981`) for CTAs, positive status badges, and wallet balances.
  - **Secondary Accent**: Soft ocean blue / indigo (`#4F46E5`) for interactive navigation links and active tabs.
  - **Surface & Cards**: White cards with crisp 1px subtle borders (`#E2E8F0`) and soft backdrop blur elevation shadows.
  - **Typography**: Inter / Outfit modern sans-serif stack.

### 5.2 Component Guidelines
- Clear badge indicators for Order Statuses:
  - `pending`: Amber / Orange pill
  - `paid` / `login_pushed`: Sky Blue pill
  - `asset_verification`: Indigo pill with 10-min countdown timer
  - `active_rental`: Emerald Green pill with live countdown timer
  - `completed`: Slate / Cool Gray pill
  - `cancelled` / `refunded`: Rose / Red pill
- Modal & Dialog popovers for QR upload and force-cancel reason confirmations.

---

## 6. Form Management & Domain Error Handling

### 6.1 Form Engine & Client Schema Validation
- **Engine**: React Hook Form combined with Zod schema resolvers.
- **Client Safety Rails**:
  - Deposit bounds validation: $1\times \text{rent} \le \text{deposit} \le 5\times \text{rent}$.
  - Concurrency & input safety bounds: positive whole numbers for `rental_days`.

### 6.2 Backend Domain Exception Mapping
- **Field Errors**: `{ "<field_name>": ["Error message"] }` (status 400) automatically populates field error states in React Hook Form.
- **Forbidden / Policy Errors**: `{ "detail": "Error message" }` (status 403 / 400) triggers a top-right toast notification banner.
- **Network / Unexpected Failures**: Generic fallback toast ("Operation failed. Please check your network connection.").

---

## 7. Codebase Directory & Module Architecture

### 7.1 Directory Layout (`frontend/src/`)
```text
frontend/src/
├── api/                # Axios interceptors & QueryClient config
├── components/ui/      # Shadcn UI primitives (Button, Card, Dialog, Badge, Input, Toast)
├── features/
│   ├── catalog/        # Game offering selectors & marketplace feed
│   ├── listings/       # Listing detail, checkout gate & listing creation form
│   ├── orders/         # Order lifecycle console, WS hooks & countdown timer
│   └── users/          # "我的" summary, auth forms & wallet balance badge
├── layouts/            # Top Navbar & Main Container layout
├── lib/                # WebSocket client, helper functions & formatters
├── routes/             # React Router route definitions
└── types/              # TypeScript interfaces matching Django API endpoints
```

---
