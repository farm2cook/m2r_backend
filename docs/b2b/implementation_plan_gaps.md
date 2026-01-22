# Professional B2B Pricing & Credit Enforcement

This plan addresses the first two critical "Gaps" in the B2B platform: ensuring financial safety (Credit Limits) and rewarding bulk purchases (Tiered Pricing).

---

## 1. Credit Limit Enforcement (Gap #1)
Currently, `credit_limit` and `current_balance` are stored on the `Customer` record but ignored during checkout.

### **Proposed Changes**
1.  **Modify `create_order` in `app/api/endpoints/orders.py`**:
    *   Add a check after calculating `total_amount`.
    *   If `(customer.current_balance + total_amount) > customer.credit_limit`, raise a `403 Forbidden` error: *"Credit limit exceeded. Please settle outstanding invoices."*
2.  **Modify `update_order` status transition**:
    *   When an order is moved from `PENDING` to `CONFIRMED`, automatically increase the `customer.current_balance`.
    *   When an invoice is marked as `PAID`, automatically decrease the `customer.current_balance`.

---

## 2. Tiered Volume Pricing (Gap #3)
Rewarding partners for larger quantities (e.g., $45 if buying 1 case, $40 if buying 10+ cases).

### **Proposed Changes**
1.  **Modify `Product` model** (or add a JSON field):
    *   Add a `volume_tiers` JSON field to the `Product` model to store thresholds (e.g., `{"10": 40.0, "50": 35.0}`).
2.  **Update `create_order` logic**:
    *   In the pricing waterfall, after checking "Contract Price", check for "Volume Tiers".
    *   Example logic: `Find the highest threshold <= order_quantity`.

---

## 3. Implementation Steps

### Phase A: Credit Enforcement
- [ ] Add balance check in `orders.py`.
- [ ] Add balance update logic in `orders.py` and `invoices.py`.

### Phase B: Volume Tiers (Schema)
- [ ] Add `volume_tiers` JSON column to `Product` table via Alembic.
- [ ] Update `Product` schema to include tiers.

### Phase C: Pricing Waterfall
- [ ] Update `create_order` to favor Volume Price if lower than Wholesale but higher than Contract.

---

## 4. Verification Plan
1.  **Test Credit Limit**: Attempt to place a $60,000 order for a customer with a $50,000 limit. Expect rejection.
2.  **Test Balance Update**: Verify that confirming an order increases the balance and paying it decreases it.
3.  **Test Volume Pricing**: Place an order for 1 case vs. 10 cases and verify the unit price changes automatically.
