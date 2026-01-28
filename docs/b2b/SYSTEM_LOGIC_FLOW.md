# System Logic Flow
> [!TIP]
> **Quick Navigation:** [Index](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_DOCUMENTATION_INDEX.md) | [Handbook](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_OPERATIONAL_HANDBOOK.md) | [Logic Spec](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_LOGIC_SPEC.md) | [Swagger Guide](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SWAGGER_MVP_GUIDE.md)

This guide explains the underlying technical logic and the high-level operational flows for both **Staff (Admin)** and **B2B Partners (Customers)**.

---

## 🏗️ 1. Technical Foundation
*   **Entity Separation**: `User` is the individual identity (Login); `Customer` is the business entity (Billing/Verification).
*   **Data Scoping**: Every Order, Invoice, and Team Member is strictly tied to a `customer_id`.
*   **Security Lock**: The `create_order` logic enforces a `Verified` status check on the parent business.

---

## 👨‍💼 2. Admin (Staff) Logical Flow
The Admin role focuses on platform management, verification, and oversight.

### A. Catalog & Content Management
1.  **Inventory Control**: Admin creates/updates `Products`. They set `stock_quantity`, `wholesale_price`, and `min_order_quantity`.
2.  **CMS Marketing**: Admin manages `BlogPosts`, `Recipes`, and `WebPages` to drive engagement and provide cooking instructions for bulk meat cuts.

## 1. User Roles & Identity
The platform distinguishes between internal operations and external partners.

1.  **Staff (User)**: The internal management team. They log in to manage products, view all orders, and verify partners.
2.  **B2B Partner (Customer)**: The business entity. They log in directly to their business profile to place bulk orders.

### B. Verification & Control
1.  **Review Dashboard**: Admin monitors the `Customer` list for businesses with `status: "submitted"`.
2.  **Verification**: After reviewing records, Admin calls `POST /customers/{id}/verify`.
    *   **Effect**: Customer -> `verified`. Users -> `is_active=True`. **Ordering Unlocked**.
3.  **Suspension (The "Revert" Action)**: Admin calls `POST /customers/{id}/suspend`.
    *   **Effect**: Customer -> `suspended`. Users -> `is_active=False`. **Ordering & Login Blocked**.

### C. Fulfillment Oversight
1.  **Global Order View**: Admin sees all orders from all companies.
2.  **Financial Audit**: Admin can view/regenerate any `Invoice` PDF and track payments against the Customer's `current_balance` and `credit_limit`.

---

## 🥩 3. B2B Partner (Customer) Logical Flow
The Customer role focuses on ordering, team management, and financial compliance.

### A. Onboarding (The "Handshake")
1.  **Registration**: A Chef registers their business. They get **Immediate Portal Access** but **Blocked Ordering**.
2.  **Logic Logic**: The business status starts as `submitted`. They can explore the catalog but must wait for Admin approval to place the first order.

### B. The Intelligent Ordering Engine
Whether via **Web Portal** or **WhatsApp**, the logic is identical:
1.  **Identity Matching**:
    *   *Web*: Linked via `User.customer_id`.
    *   *WhatsApp*: Linked via the `From` phone number matching a `Customer` record.
2.  **Pricing Priority (The Waterfall)**:
    1.  **Contract Price**: Priority #1 (Specific price set for that partner in `partner_prices`).
    2.  **Wholesale Price**: Default B2B price.
    3.  **Retail Price**: Fallback.
3.  **Stock Lock**: If `Order Quantity` > `Live Stock`, the order is rejected immediately.
4.  **Auto-Financials**: Upon successful order creation, the system triggers `InvoiceService` to create a record and generate a **PDF Invoice** instantly.

### C. Team Management (Sub-Admins)
1.  **Delegation**: The Org Head (Owner) invites staff via `/users/invite`.
2.  **Minimal Rights**: The Owner can set `permissions: ["catalog.view"]` for a junior chef, preventing them from seeing financial invoices or placing orders.

---

## 🔄 4. The Complete Transactional Lifecycle

```mermaid
sequenceDiagram
    participant P as B2B Partner
    participant S as System Logic
    participant A as Admin
    
    P->>S: Register Business (Pending)
    A->>S: Verify Business (Verified)
    Note over P,S: Partner can now Login & Order
    
    alt Web Ordering
        P->>S: Place Order via Swagger/UI
    else WhatsApp Ordering
        P->>S: "ORDER 10 CHICKEN"
    end
    
    S->>S: Check stock_quantity
    S->>S: Apply PartnerPrice logic
    S->>S: Deduct Stock
    S->>S: Trigger Invoice Generation
    S-->>P: Order Confirmed + Invoice PDF URL
    
    A->>S: View All Invoices for Settlement
```

---

## 📊 5. Comparison Table

| Feature | Admin (Staff) Logic | B2B Partner Logic |
| :--- | :--- | :--- |
| **Visibility** | Every company, every order. | Strictly their own business data. |
| **Pricing** | Sets the Wholesale Prices. | Gets Contract vs Wholesale automatically. |
| **CMS** | Can create/edit/delete content. | Can only read blogs/recipes. |
| **Financials** | Approves credits and tracks balance. | Must stay within Credit Limit. |
| **Team** | Created by Superuser. | Org Head creates Sub-Admins. |
