# B2B Operational Handbook
> [!TIP]
> **Quick Navigation:** [Index](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_DOCUMENTATION_INDEX.md) | [Logic Flow](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SYSTEM_LOGIC_FLOW.md) | [Logic Spec](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_LOGIC_SPEC.md) | [Swagger Guide](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SWAGGER_MVP_GUIDE.md)

This document explains the unified architecture, the API ecosystem, and the roadmap for transitioning from an MVP to a full-fledged B2B enterprise system.

---

## 1. The Unified Identity Architecture (The "Split")
The platform strictly separates **Internal Management** from **External Businesses**.

### **Identity A: Staff (The User Table)**
- **Role**: Admin, Manager, Fulfillment.
- **Scope**: Can see all businesses, all orders, and manage Global Inventory.
- **Auth Identifier**: Internal Email.

### **Identity B: Partner (The Customer Table)**
- **Role**: Business Owner / Procurement.
- **Scope**: Can only see their own business profile and their own order history.
- **Auth Identifier**: Business Email.

---

## 2. API Endpoint Directory

### A. Authentication (Unified)
| Endpoint | Method | Access | Description |
| :--- | :--- | :--- | :--- |
| `/auth/login` | POST | Public | Returns a JWT with `identity_type: "staff"` or `"partner"`. |
| `/auth/register`| POST | Public | Creates a **Customer** record with credentials directly. |

### B. Core B2B Operations (Partner Focused)
| Endpoint | Method | Identity | Description |
| :--- | :--- | :--- | :--- |
| `/products/` | GET | Both | Browse the catalog with wholesale pricing visibility. |
| `/orders/` | POST | Both | Partners place orders. Staff can create on behalf of partners. |
| `/orders/` | GET | Both | Partners see *their* orders. Staff see *all* orders. |
| `/customers/me`| GET/PUT | Partner | Manage business records (Tax ID, billing address). |
| `/invoices/me` | GET | Partner | View and download pending/past invoices. |

### C. Management & Oversight (Staff Only)
| Endpoint | Method | Role | Description |
| :--- | :--- | :--- | :--- |
| `/users/` | CRUD | Admin | Manage internal staff accounts. |
| `/customers/{id}/verify` | POST | Staff | Activates a business. **Unlocks Ordering**. |
| `/customers/{id}/suspend`| POST | Staff | Disables a business. **Blocks Login**. |
| `/products/` | POST/PUT | Staff | Manage inventory, SKUs, and wholesale price points. |
| `/whatsapp/send-message` | POST | Staff | Manually message a business contact via WhatsApp. |
| `/reports/sales` | GET | Staff | Cross-company revenue and performance analytics. |

---

## 3. Supplemental B2B Modules

### A. Commercial & Pricing (The "B2B Engine")
*   **Partner Pricing**: Staff can set "Contract Prices" for specific businesses. If a contract price exists, it overrides the wholesale price for that partner.
*   **Catalog**: Provides a structured, searchable view of products. It can be filtered by category or availability.
*   **Promotions**: Coupon-based discounts for marketing campaigns. Can be used for "First Order" discounts or loyalty rewards.

### B. Marketing & Engagement (CMS)
*   **CMS**: Manages `WebPages` (About Us, Contact), `BlogPosts` (Market Updates), and `Recipes` (How to cook bulk primal cuts). This drives SEO and partner education.

### C. Logistics & Finance (Foundational)
*   **Locations**: **[NEW]** Partners can now manage multiple delivery addresses (e.g., "Main Kitchen", "Downtown Branch"). Orders are explicitly linked to a specific `location_id`.
*   **Payments**: Integrated with **Stripe**. Supports generating payment links for invoices and managing digital wallets.
*   **Sales**: Manages internal "Sales Agents" who manage a portfolio of business accounts.

---

## 4. Road to Full-Fledge B2B (The Gap Analysis)

### ✅ 1. Credit-Limit Enforcement (Financial)
- **Current**: We store `credit_limit` and `current_balance`, but the Order API doesn't check them.
- **Gap**: Order placement should be blocked if `order_total + current_balance > credit_limit`.

### ✅ 2. B2B Team Role Management (Operational)
- **Current**: Single login per business.
- **Gap**: Larger restaurants need multiple logins (e.g., *Head Chef* can order up to $1k, *General Manager* must approve orders over $5k).

### ✅ 3. Tiered Volume Pricing (Commercial)
- **Current**: Standard wholesale price or a single custom `PartnerPrice`.
- **Gap**: Automatic discounts based on volume (e.g., "Buy 10 cases of Chicken, get 5% off").

### ✅ 4. Logistics & Driver App (Fulfillment)
- **Current**: Status just changes to `OUT_FOR_DELIVERY`.
- **Gap**: A lightweight mobile view for delivery drivers to "Confirm Delivery" via photo or signature, which then automatically updates the order status to `DELIVERED`.

### ✅ 5. Advanced Inventory & WMS (Supply Chain)
- **Current**: Basic `stock_quantity`.
- **Gap**: Low-stock alerts for the management team and "Inbound Shipments" tracking (when the warehouse receives new meat from suppliers).

### ✅ 6. Subscription / Recurring Orders (User Flow)
- **Current**: Single manual orders only.
- **Gap**: "Standing Orders" (e.g., "Send me 100lb of Ground Beef every Tuesday morning automatically").

### ✅ 7. Multi-Location Support (Corporate)
- **Current**: One email = One business address.
- **Gap**: One corporate account managing 5 different restaurant branches with different delivery addresses but a single centralized bill.

### ✅ 8. Regional Pricing (Logistics Gap)
- **Current**: One price globally.
- **Gap**: Meat prices fluctuate by region. The system needs "Price Lists" based on the `Location` of the partner.

### ✅ 9. Sales Agent Commissions (Commercial Gap)
- **Current**: Staff can see sales reports.
- **Gap**: Automatic commission calculation for sales agents based on the revenue generated from their assigned `Customer` accounts.

### ✅ 10. Multi-Currency & Tax Automation (Finance Gap)
- **Current**: Hardcoded currency/Manual Tax.
- **Gap**: Automatic tax calculation (VAT/GST) based on the partner's location and support for multi-currency settlements.

### ✅ 11. B2B Loyalty Tiers (Marketing Gap)
- **Current**: basic verification.
- **Gap**: Loyalty Tiers (Silver, Gold, Platinum) where partners unlock steeper discounts automatically based on their "Annual Spend."

### ✅ 12. Digital Signature for Invoices (Legal Gap)
- **Current**: PDF summary.
- **Gap**: Integration with DocuSign or similar to ensure high-value B2B contracts and invoices are legally binding.
