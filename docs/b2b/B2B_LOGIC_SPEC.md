# B2B Logic Specification
> [!TIP]
> **Quick Navigation:** [Index](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_DOCUMENTATION_INDEX.md) | [Handbook](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_OPERATIONAL_HANDBOOK.md) | [Logic Flow](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SYSTEM_LOGIC_FLOW.md) | [Swagger Guide](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SWAGGER_MVP_GUIDE.md)

This document defines the formal state machine and logic flow for B2B Users and Customers.

## 1. Onboarding State Machine

### A. Customer (The Business)
| State | Trigger | Effects |
| :--- | :--- | :--- |
| **DRAFT** | Public Registration or Admin Manual Creation | `is_verified=False`. Ordering blocked. |
| **SUBMITTED** | User updates Tax ID & Business Records | Records pending review. |
### A. Business (The Identity & Account)
| State | Trigger | Access |
| :--- | :--- | :--- |
| **DRAFT** | Public Registration or Admin Manual Creation | `is_verified=False`. Ordering blocked. |
| **SUBMITTED** | User updates Tax ID & Business Records | Records pending review. |
| **VERIFIED** | Admin calls `/verify` endpoint | **Ordering Unlocked**. |
| **SUSPENDED**| Admin calls `/suspend` endpoint | **Ordering & Login Blocked**. |

> [!NOTE]
> B2B Partners log in directly using the **Customer** email and password. There is no separate linked "User" record for partners.

### B. Staff (Management)
Staff accounts are stored in the `User` table and are used strictly for internal management, fulfillment, and administration.

---

## 2. Onboarding Paths

### Path 1: Self-Registration (Public)
1.  **Register**: User -> **Active**. Customer -> **Submitted** (if info provided).
2.  **Access**: User **can login immediately** to see catalog but cannot buy.
3.  **Verification**: Admin reviews business record and calls `/verify`.
4.  **Unlock**: Business is Verified. Ordering is now live for all users.

### Path 2: Admin-Initiated
1.  **Creation**: Admin creates User (**Active**) and Customer (**Draft**).
2.  **Access**: User logs in to provide full business records.
3.  **Submission**: User updates profile -> Status moves to **Submitted**.
4.  **Verification**: Admin triggers `/verify`. Ordering is unlocked.

---

## 3. Team & Permissions Logic

### Org Head (The Boss)
- Created during onboarding.
- Has `is_org_head = True`.
- Can invite team members to their business via `/users/invite`.

### Sub-Admin / Staff
- Invited by Org Head or Platform Admin.
- Linked via `customer_id`.
- **Minimal Rights**: Receives a `permissions` JSON (e.g., `["catalog.view"]`).
- **Data Scoping**: Can only see orders and invoices related to their `customer_id`.

---

## 4. Enforcement Logic (Security Gates)
- **Gate 1: JWT Authentication**: User must have a valid token.
- **Gate 2: Active User Check**: `is_active` must be `True`.
- **Gate 3: Verified Business Check**: `Order` creation requires `Customer.is_verified == True`.
- **Gate 4: Ownership Check**: `User.customer_id` must match `Order.customer_id` / `Invoice.customer_id`.
