# Ubiquitous Language & Domain Glossary

This file serves as the **Domain-Driven Design (DDD) Ubiquitous Language** reference for the Game Account Rental Marketplace codebase. 

All model names, field names, service interfaces, API serializers, and test suites MUST adhere strictly to these terms.

---

## 1. Bounded Contexts

```
+-----------------------------------------------------------------------------------+
| Catalog Context                                                                   |
| - Game (playable title)                                                           |
| - ServiceType (account_rental, etc.)                                              |
| - Offering (Game x ServiceType junction)                                          |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Listings Context                                                                  |
| - Listing (published rental offer under an Offering by a Seller)                  |
| - Status: pending_review -> active -> rented -> rejected                          |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Orders Context                                                                    |
| - Order (rental agreement for one Listing between Buyer and Seller)               |
| - Status: pending -> paid -> active -> completed / cancelled                      |
| - Snapshots: rent, deposit, rental_days, paid_at, ends_at                         |
+-----------------------------------------------------------------------------------+
                                         |
                                         v
+-----------------------------------------------------------------------------------+
| Payments & Settlement Context                                                     |
| - Payment (inbound payment attempt via provider fake/alipay/wechat)               |
| - Disbursement (money-out intent: deposit_refund, seller_payout, full_refund)     |
| - Status: pending_approval -> approved -> executed / rejected                     |
+-----------------------------------------------------------------------------------+
```

---

## 2. Ubiquitous Terms & Domain Roles

### Roles
- **User**: Logged-in person on the platform. Can act as both Buyer and Seller on different orders. *(Forbidden: Account, Customer)*.
- **Seller**: User who publishes a Listing for a game account they control. *(Forbidden: Owner, Landlord)*.
- **Buyer**: User who places and pays for a rental Order on someone else's Listing. *(Forbidden: Renter, Tenant)*.
- **Manager**: Platform operator managing listings, approval, and disbursements via Admin. *(Forbidden: CS, Admin)*.

### Entities & Concepts
- **Game**: Playable title stored as a catalog row.
- **ServiceType** / **Hall**: Type of marketplace service (`account_rental`). Seller-facing “hall” = ServiceType code.
- **Offering**: Manager-only junction pairing a Game and a ServiceType (availability + rates + optional schema override). Not a seller pick list label.
- **Listing**: Seller offer under one Offering (`pending_review`, `active`, `rented`, …) with optional `attributes`.
- **Publish schema**: Field defs on ServiceType/Game/Offering override; effective merge for validate-on-create.
- **Listing attributes**: Seller-supplied dynamic values on a Listing, validated against publish schema.
- **Order**: Buyer's rental of one Listing (Phase C FSM: pending → … → refunded).
- **Rent**: Rental fee amount (¥).
- **Deposit**: Security deposit amount (¥).
- **Pay Total**: Rent + handling fee amount + Deposit (Phase C).
- **Disbursement**: Money-out intent (`deposit_refund`, `seller_payout`, `full_refund`, …).

---

## 3. Forbidden Terminology Matrix

| Forbidden Alias | Ubiquitous Domain Term | Reason |
| :--- | :--- | :--- |
| `Customer` | `User` | Overloaded; users play both roles (Buyer/Seller) |
| `Ad`, `Post`, `Product` | `Listing` | `Listing` specifically represents market availability |
| `Booking`, `Trade`, `Transaction` | `Order` | `Order` captures the rental contract lifecycle |
| `State`, `Phase`, `Stage` | `Status` | Standard Django convention enforced by `common.E001` |
| `Bond`, `Escrow` | `Deposit` | Phase A/B uses `Deposit` snapshot on Order |
| Seller “pick an Offering” | Game + Hall (ServiceType) | Offering is Manager matrix language; API resolves it |

---

## 4. Reference
Detailed domain conventions and operational playbooks are maintained in [CONTEXT.md](file:///Users/levi/Desktop/account-renting/CONTEXT.md).
