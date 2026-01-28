# Swagger Testing Guide - B2B Meat Platform

This guide explains how to use the built-in Swagger UI to test the "Organization Master" and Permission flows.

## 1. Access Swagger UI
1.  Ensure your server is running:
    ```powershell
    .\venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
    ```
2.  Open your browser to: [http://localhost:8000/docs](http://localhost:8000/docs)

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
      "business_description": "Italian restaurant specializing in Wagyu beef."
    }
    ```
3.  **Execute**. Notice the response says `is_active: true`. **You CAN login immediately** to see the catalog, but you cannot place orders yet.

### B. Admin Verification (Activation)
1.  **Authorize** as the main admin (`admin@b2bmeat.com`).
2.  Find **customers** group -> `POST /api/v1/customers/{id}/verify`.
3.  Enter the ID of the new customer (check the register response).
4.  **Execute**. This activates the user and verifies the business.
5.  Now you can **Login** with `newchef@restaurant.com`!

## 3. Test: Invite a Team Member with Permissions
**Scenario**: You are the Head, confirming you can grant specific rights.

1.  Scroll to **Teams** section.
2.  Open `POST /api/v1/teams/invite`.
3.  Click **Try it out**.
4.  In the **Request body**, paste:
    ```json
    {
      "email": "headchef@steakhouse.com",
      "password": "password123",
      "full_name": "Head Chef"
    }
    ```
5.  Click **Execute**.
6.  **Success**: You should see a `200 OK` response with the new user details, including `permissions`.

## 4. Test: Verify Restrictions (Optional)
**Scenario**: Log in as the new "Manager" and try to do something allowed/disallowed.

1.  Click **Authorize** -> **Logout**.
2.  Login with:
    -   **Username**: `manager@b2bmeat.com`
    -   **Password**: `password123`
3.  Try `GET /api/v1/orders/`.
    -   If the backend checks `orders.view` permission, it should work.
    -   *Note: Currently, we need to enforce these checks in `deps.py` to make this fully functional.*

## 5. View Your Profile
1.  Go to `GET /api/v1/users/me`.
2.  Execute.

## 6. Verify Admin Role Menus (Staff Only)
**Scenario**: Log in as a specialized Admin Staff to see menu restrictions.

1.  **Login**:
    -   **Username**: `finance@b2bmeat.com`
    -   **Password**: `password123`
2.  **Execute**.
3.  **Check Response**:
    -   Look at the `user` object in the response body.
    -   `permissions` should list: `["invoices.view", "payments.view", "reports.view"]`.
    -   The Frontend would use this to *only* show the Finance & Reports menus.
