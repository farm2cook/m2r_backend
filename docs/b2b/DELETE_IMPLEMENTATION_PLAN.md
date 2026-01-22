# Implementation Plan: Adding DELETE Endpoints

The goal is to provide Administrative DELETE functionality for core entities in the B2B Meat Platform.

## 🛡️ Security Requirement
All DELETE endpoints must be restricted to Superusers via the `deps.get_current_active_superuser` dependency.

---

## 1. 👥 User Management
Add `DELETE /api/v1/users/{user_id}` to `app/api/endpoints/users.py`.
- **Validation**: Ensure the user exists and the Admin is not deleting themselves (optional but recommended).

## 2. 🏢 Customer Management
Add `DELETE /api/v1/customers/{customer_id}` to `app/api/endpoints/customers.py`.
- **Note**: Deleting a customer should ideally handle related entities (Users, Orders) or at least prevent orphaned records. For this MVP, we will perform a direct delete, assuming the Admin knows what they are doing.

## 3. 🥩 Product Management
Add `DELETE /api/v1/products/{product_id}` to `app/api/endpoints/products.py`.
- **Validation**: Ensure the product isn't being used in an active order (optional, but good for data integrity).

## 4. 📝 CMS Management
Add DELETE endpoints to `app/api/endpoints/cms.py`:
- `DELETE /api/v1/cms/pages/{id}`
- `DELETE /api/v1/cms/blog/{id}`
- `DELETE /api/v1/cms/recipes/{id}`

---

## 🧪 Verification Plan
- Use Swagger UI to verify that the DELETE buttons appear for Admins.
- Test that a non-admin user receives a `403 Forbidden` or `401 Unauthorized` when attempting to access these endpoints.
