# Swagger MVP Guide
> [!TIP]
> **Quick Navigation:** [Index](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_DOCUMENTATION_INDEX.md) | [Handbook](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_OPERATIONAL_HANDBOOK.md) | [Logic Flow](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/SYSTEM_LOGIC_FLOW.md) | [Logic Spec](file:///C:/Users/sai nanda G/.gemini/antigravity/brain/667582c8-3b54-461a-b23c-bcd2d947379f/B2B_LOGIC_SPEC.md)

Follow these steps to verify the entire B2B meat ordering flow using the interactive API documentation.

## 1. Access Swagger UI
1.  Open [http://localhost:8000/docs](http://localhost:8000/docs) in your browser.
2.  Ensure your server is running (`uvicorn app.main:app`).

---

## Step 2: B2B Onboarding (Register & Verify)
*Goal: Create a new account and approve it.*

### A. Public Registration (Pending)
1.  Find **auth** group -> `POST /api/v1/auth/register`.
2.  Paste this body:
    ```json
    {
      "email": "newchef@restaurant.com",
      "password": "password123",
      "full_name": "New Chef",
      "business_name": "The New Grill House",
      "tax_id": "T-999-000",
      "business_phone": "+15550999",
      "business_address": "456 Butcher Lane, Meat City",
      "business_description": "Premium steakhouse focusing on dry-aged beef."
    }
    ```
3.  **Execute**. Notice the response is a **Customer** object. **You CAN login immediately** with these credentials to explore the catalog, but ordering is locked.

### B. Admin Verification (Activation)
1.  **Authorize** as the main admin (`admin@b2bmeat.com`).
2.  **Verify**: Locate `POST /api/v1/customers/{customer_id}/verify`. Enter the `id` from registration (e.g., `4`).
3.  **Execute**. Notice `status: "verified"`.
    - *The customer can now place orders.*

### C. How to Revert (Suspension)
1.  **Revert**: If you need to undo verification or block a user, use `POST /api/v1/customers/{customer_id}/suspend`.
2.  **Execute**. Notice `is_active: false` and `status: "suspended"`.
    - *The partner is immediately blocked from logging in.*

5.  Now you can **Login** with `newchef@restaurant.com`!

---

## Step 3: Manage Your Team (Sub-Admins)
*Goal: Org Head creates a staff account with limited rights.*

1.  Find **users** group -> `POST /api/v1/users/invite`.
2.  Paste this body:
    ```json
    {
      "email": "staff@thegrill.com",
      "full_name": "Grill Staff",
      "password": "password123",
      "permissions": ["orders.view", "catalog.view"]
    }
    ```
3.  **Execute**. Notice this user is linked to the **same customer_id** as the chef.

---

## Step 4: View Products (Inventory)
*Goal: Identify what you want to buy.*

1.  Find **products** group -> `GET /api/v1/products/`.
2.  Click **Try it out** -> **Execute**.
3.  **Find a Product ID** (e.g., `id: 2` for Ribeye Steak) and note its `stock_quantity`.

---

## Step 5: Place an Order
*Goal: Create a formal order in the system.*

1.  Find **orders** group -> `POST /api/v1/orders/`.
2.  Click **Try it out**.
3.  Paste this JSON body (Adjust IDs as needed):
    ```json
    {
      "customer_id": 2,
      "items": [
        {
          "product_id": 2,
          "quantity": 5
        }
      ],
      "notes": "Testing via Swagger",
      "payment_terms": "Net 30",
      "po_number": "PO-SWAG-001"
    }
    ```
4.  Click **Execute**.
5.  **Copy the newly created `id`** (e.g., `id: 6`) from the response.

---

## Step 6: Verify Stock Deduction
*Goal: Confirm the system automatically reduced inventory.*

1.  Go back to `GET /api/v1/products/`.
2.  **Execute** again.
3.  Check the Ribeye (`id: 2`). Its `stock_quantity` should be **5 units lower** than before.

---

## Step 7: Automatic Invoice (Automatic)
*Goal: Check that the invoice was generated instantly.*

1.  Find **invoices** group -> `GET /api/v1/invoices/`.
2.  **Execute**.
3.  You should see an invoice linked to the **Order ID** from Step 5.
4.  Notice the `pdf_url` - the file is generated automatically!

---

## Step 8: Check CMS (Content Management)
*Goal: Manage Blog Posts, Web Pages, and Recipes.*

1.  Find **cms** group.
2.  **View Blog**: Open `GET /api/v1/cms/blog` -> **Execute**.
    - You should see "The Art of Butchery" and other seeded posts.
3.  **View Recipes**: Open `GET /api/v1/cms/recipes` -> **Execute**.
    - You should see "Perfect Ribeye Steak".
4.  **Create a Page**: Open `POST /api/v1/cms/pages`.
    - Body:
      ```json
      {
        "title": "Contact Us",
        "slug": "contact",
        "content": "Email us at support@meat.com"
      }
      ```
    - **Execute** and verify it appears in `GET /api/v1/cms/pages`.

---

## Step 9: WhatsApp Simulation
*Goal: Test the chatbot logic.*

1.  Find **whatsapp** group -> `POST /api/v1/whatsapp/webhook`.
2.  Click **Try it out**.
3.  Fill in the form data:
    - **Body**: `ORDER 5 RIBEYE`
    - **From**: `+15550202` (The Steakhouse Group's registered number)
4.  Click **Execute**.
5.  **Response**: You should see a Twilio XML response: `✅ *Order #X Placed!*`.
