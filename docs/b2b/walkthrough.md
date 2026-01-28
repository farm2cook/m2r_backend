# B2B Meat Platform MVP Walkthrough

## Overview
This walkthrough demonstrates the completed B2B Meat Ordering Platform MVP.
The system has been refined to enforce a **Single User per Business** model, complex Teams features have been removed, and the core "Order-to-Invoice" flow is fully functional including WhatsApp integration.

## Key Features Verified

### 1. Simplified B2B Architecture
- **Requirement**: One user account = One business entity.
- **Change**: Removed `teams` module completely.
- **Verification**: `teams.py` deleted, Router removed. Login response simplified.

### 2. WhatsApp Ordering
- **Requirement**: Place orders via chat.
- **Feature**: `POST /api/v1/whatsapp/webhook` handles commands.
- **Commands Verified**:
  - `CATALOG`: Returns top products with stock.
  - `ORDER [QTY] [PRODUCT]`: Checks stock, creates order, deducts stock.
  - `ORDER [ID]`: Checks status.

### 3. Strict Stock Validation
- **Requirement**: Prevent overselling.
- **Verification**: API rejects orders if `quantity > stock_quantity`.
- **Message**: "Not enough stock for [Product]. Only [X] available."

### 4. Invoice Generation
- **Requirement**: Login -> Order -> Invoice.
- **Feature**: `POST /api/v1/invoices/` generates a PDF invoice.
- **Verification**:
  - **Script**: `test_invoice_flow.py`
  - **Result**: Successfully creates invoice linked to Order.
  - **Output**: Returns valid PDF URL (e.g., `/static/invoices/invoice_123.pdf`).

### 5. Credit Limit Enforcement
- **Requirement**: Prevent B2B debt over-extension.
- **Verification**: `POST /api/v1/orders/` rejects orders if `total + balance > limit`.
- **Logic**: 
  - Status `CONFIRMED` increases balance.
  - Status `CANCELLED` reverses balance.
  - `POST /api/v1/invoices/{id}/pay` marks paid and decreases balance.

### 6. Tiered Volume Pricing
- **Requirement**: Automated bulk discounts.
- **Verification**: `Product.volume_tiers` (JSON) stores thresholds.
- **Example**: 
  - Wholesale @ 5 units: $400.0
  - Tier 1 @ 10 units: $700.0 (Discounted)
  - Tier 2 @ 60 units: $3600.0 (Steepest Discount)

## How to Test the Flow

### 1. Login
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
     -d "username=admin@b2bmeat.com&password=password123"
```

### 2. Check Catalog (WhatsApp Style)
Send `CATALOG` to your Twilio number or simulate:
```bash
curl -X POST http://localhost:8000/api/v1/whatsapp/webhook \
     -d "Body=CATALOG&From=whatsapp:+15550202"
```

### 3. Place Order (API)
```bash
curl -X POST http://localhost:8000/api/v1/orders/ \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"customer_id": 9, "items": [{"product_id": 11, "quantity": 5}]}'
```

### 4. Generate Invoice
```bash
curl -X POST http://localhost:8000/api/v1/invoices/ \
     -H "Authorization: Bearer YOUR_TOKEN" \
     -H "Content-Type: application/json" \
     -d '{"customer_id": 9, "order_id": 11, "amount_due": 3104.73, "due_date": "2026-01-30T00:00:00", "status": "draft"}'
```

---

## Technical Fixes
> [!IMPORTANT]
> **Pydantic Compatibility Fixed**: The project uses Pydantic V1 (1.10.x). Code was updated to use `orm_mode = True` instead of the V2 `from_attributes = True` syntax, resolving 500 Internal Server Errors on order retrieval.

> [!NOTE]
> **Seed Data**: `seed_b2b.py` was updated to ensure Enum values are stored as strings correctly in the database.

## Next Steps
- Run `tests/manual_test_invoice.py` (renamed from `test_invoice_flow.py`) to verify locally.
- Deploy to Staging.
