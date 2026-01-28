# Architecture Refinement: Management vs. B2B Identity Separation

## Goal
To distinguish between the **Management/Staff** side and the **B2B Partner** side.
- **Users**: Purely for internal staff and administrators.
- **Customers**: Represent B2B partners, holding both business data and login credentials.

## Proposed Changes

### 1. Database & Models
#### [MODIFY] [customer.py](file:///d:/projects/meat-backed/app/models/customer.py)
- Add `hashed_password = Column(String(255), nullable=True)` to allow B2B login.
- Add `is_active = Column(Boolean, default=True)` for account-level disabling.
- Ensure `email` is used as the login identifier.

#### [MODIFY] [user.py](file:///d:/projects/meat-backed/app/models/user.py)
- Remove `customer_id`, `is_org_head`, `tax_id`, `business_name`, `business_address`, `business_phone`, `business_description`.
- *Rationale*: These fields now belong exclusively to the `Customer` entity.

### 2. Authentication Flow
#### [MODIFY] [api/endpoints/auth.py](file:///d:/projects/meat-backed/app/api/endpoints/auth.py)
- **Login**: Update `login/access-token` to check:
    1.  The `users` table (Staff).
    2.  If not found, the `customers` table (B2B Partner).
- **JWT Claims**: add a `type` claim (e.g., `identity_type: "staff"` or `"partner"`) to the token.

#### [MODIFY] [api/deps.py](file:///d:/projects/meat-backed/app/api/deps.py)
- Update `get_current_user` to decode the `identity_type`.
- If `partner`, fetch from the `Customer` table instead of `User`.

### 3. Business Logic
#### [MODIFY] [api/endpoints/customers.py](file:///d:/projects/meat-backed/app/api/endpoints/customers.py)
- `create_customer` (Admin Only): Add `password` field to the input schema.
- **Verification**: The `/verify` endpoint will continue to set `is_verified=True`, which is the gate for ordering.

### 4. Registration Path
- Public `/auth/register` will now create a **Customer** record directly with credentials, instead of a User + Customer linked pair.

## Verification Plan

### Automated Tests
- `test_login_staff`: Verify staff can login and access admin endpoints.
- `test_login_partner`: Verify B2B partners can login and access order history.
- `test_registration_redirect`: Verify registration creates a login-capable Customer.

### Manual Verification
- Share a generated password with a B2B partner in the Swagger UI and verify they can login and use the `/customers/me/password` (to be created) to change it.
