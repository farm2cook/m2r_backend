# B2B Meat Platform - Complete Logic & Flow (MVP)

The application is a simplified B2B ordering system for the meat industry, enforcing a **Single User per Business** model and multi-channel ordering (API + WhatsApp).

---

## 1. System Architecture

```mermaid
graph TD
    A[B2B Buyer] -->|Login| B(API /auth/login)
    A -->|WhatsApp Message| C(Twilio Webhook)
    
    subgraph "Ordering Flow"
    B -->|Place Order| D[Order Engine]
    C -->|Natural Language| D
    D -->|Stock Validate| E[(PostgreSQL)]
    D -->|Success| F[Generate Invoice]
    end
    
    F -->|PDF| G[Static Storage]
    F -->|Notification| H[WhatsApp Push]
```

---

## 2. Core Business Logic

### A. Authentication & User Model
- **Constraint**: Each business (`Customer`) has exactly **one** primary user.
- **Roles**: 
  - `staff`: Internal admin (Owner, Sales).
  - `buyer`: External B2B customer.
- **Token**: Returns JWT with user profile and business linkage.

### B. Intelligent Ordering & Onboarding
- **Strict Stock**: Validation happens before order creation. If stock < request, returns: `"Not enough stock for [Item]. Only [X] available."`
- **Double-Path Onboarding**:
    1.  **Self-Registration Path**: User registers via `/auth/register`. Account starts as **Active** (Access to Portal). Business starts as `Draft/Submitted`. Admin must call `/verify` to unlock ordering.
    2.  **Admin-Initiated (Demo) Path**: Admin creates a `User` (Active) and a `Customer` (Unverified). User logs in with demo credentials, submits their business records, and Admin kemudian calls `/verify` to unlock ordering.
- **Order Security Lock**: All users are blocked from placing orders until their `Customer` (Company) record is marked `is_verified=True`.
- **Pricing**:
    1.  **Contract Price**: Priority #1. Partner-specific prices stored in `partner_prices`.
    2.  **Wholesale Price**: Default for verified B2B accounts.
    3.  **Standard Price**: Fallback.

### C. Team Management & Permissions
- **Org Head**: The primary user for a customer (e.g. Owner/Chef).
- **Sub-Admin/Staff**: Org Heads can invite team members via `/users/invite`.
- **Granular Rights**: Invited members can be assigned specific rights (e.g. `["orders.view", "catalog.view"]`) which are returned in the JWT for frontend menu filtering.
- **Data Scoping**: Team members are automatically joined to the `customer_id` of their Org Head.

### D. WhatsApp Conversational Interface
Users can interact with the bot using simple triggers:
- `CATALOG`: Lists top products, prices, and live stock.
- `ORDER 5 CHICKEN`: Fuzzy match "Chicken" in database -> Check Stock -> Create Order.
- `ORDER 123`: Checks the status of Order #123.

### E. Automated Invoicing
- **Trigger**: Invoices are now **automatically generated** as soon as an order is placed.
- **Output**: A professional PDF is created using `FPDF` immediately, including itemized totals and billing info.
- **Storage**: PDF files are served from `static/invoices/`.

---

## 3. Technology Stack Detail
- **Backend**: FastAPI (Python 3.10+).
- **Database**: PostgreSQL (Neon Serverless).
- **Validation**: Pydantic V1 (using `orm_mode = True`).
- **PDF**: FPDF Library.
- **WhatsApp**: Twilio Messaging API.

---

## 4. Logical Step-by-Step Flow

1.  **Setup**: Admin seeds database with Products and 1 Customer.
2.  **Discovery**: Customer sends `CATALOG` via WhatsApp or checks `/products`.
3.  **Transaction**: Customer places order for 10 units. System verifies stock (say 50 available).
4.  **Deduction**: System deducts 10 from stock (remaining: 40).
5.  **Billing**: System **automatically** creates an Invoice and generates a PDF linked to the Order.
6.  **Delivery**: Invoice PDF URL is sent back to the customer via WhatsApp/Email.
