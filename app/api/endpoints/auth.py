from datetime import timedelta
from typing import Any, Optional, Union
from fastapi import APIRouter, Depends, HTTPException, status, Form, Body, Request
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.core import security
from app.core.config import settings

router = APIRouter()

@router.post("/login", response_model=schemas.Token)
async def login(
    request: Request,
    db: Session = Depends(deps.get_db),
    username: Optional[str] = Form(None),
    password: Optional[str] = Form(None),
    identity_type: Optional[str] = Form(None)
) -> Any:
    """
    Unified login for Staff and Partners. 
    Supports both JSON and Form-data.
    """
    # 0. Extract credentials
    # If it's JSON, extract from body
    content_type = request.headers.get("Content-Type", "")
    if "application/json" in content_type:
        try:
            body = await request.json()
            username = username or body.get("username")
            password = password or body.get("password")
            identity_type = identity_type or body.get("identity_type")
        except:
            pass

    if not username or not password:
         raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Username and password are required"
        )

    # 1. Check for Staff if no identity_type or identity_type == 'staff'
    if not identity_type or identity_type == "staff":
        staff = db.query(models.User).filter(models.User.email == username).first()
        
        # Support Driver OTP Login (Mobile: 9154345918 / OTP: 9640)
        is_driver_otp = (username == "9154345918" and password == "9640")
        
        if staff and (security.verify_password(password, staff.hashed_password) or is_driver_otp):
            if not staff.is_active:
                raise HTTPException(status_code=400, detail="Inactive staff account")
            
            access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
            return {
                "access_token": security.create_access_token(
                    data={"sub": str(staff.id), "type": "staff"}, 
                    expires_delta=access_token_expires
                ),
                "token_type": "bearer",
                "user": {
                    "id": staff.id,
                    "full_name": staff.full_name,
                    "email": staff.email,
                    "role": staff.role,
                    "identity_type": "staff",
                    "permissions": staff.permissions or []
                }
            }

    # 2. Check for Partner if no identity_type or identity_type == 'partner'
    # Or if staff check was skipped/failed but identity_type was not explicitly 'staff'
    if not identity_type or identity_type == "partner":
        partner = db.query(models.Customer).filter(models.Customer.email == username).first()
        if partner and security.verify_password(password, partner.hashed_password):
            if not partner.is_active:
                raise HTTPException(status_code=400, detail="Inactive partner account")
            
            access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
            return {
                "access_token": security.create_access_token(
                    data={"sub": str(partner.id), "type": "partner"}, 
                    expires_delta=access_token_expires
                ),
                "token_type": "bearer",
                "user": {
                    "id": partner.id,
                    "full_name": partner.name,
                    "email": partner.email,
                    "role": "partner",
                    "identity_type": "partner",
                    "is_verified": partner.is_verified,
                    "status": partner.status
                }
            }

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Incorrect email or password",
    )


@router.get("/me", response_model=Union[schemas.User, schemas.Customer])
def read_user_me(
    current_user: Any = Depends(deps.get_current_active_user),
) -> Any:
    """
    Get current user.
    """
    return current_user


@router.post("/register", response_model=schemas.Customer)
def register(
    *,
    db: Session = Depends(deps.get_db),
    user_in: schemas.CustomerRegister,
) -> Any:
    """
    Public registration creates a CUSTOMER directly.
    """
    # Check if email taken in either table
    if db.query(models.User).filter(models.User.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Email already registered as staff.")
    
    if db.query(models.Customer).filter(models.Customer.email == user_in.email).first():
        raise HTTPException(status_code=400, detail="Business already registered.")

    customer = models.Customer(
        name=user_in.name,
        email=user_in.email,
        phone=user_in.phone,
        address=user_in.address,
        business_name=user_in.business_name,
        tax_id=user_in.tax_id,
        business_description=f"{user_in.business_type} | {user_in.years_in_business} years | {user_in.business_description or ''}",
        hashed_password=security.get_password_hash(user_in.password),
        customer_type="b2b",
        billing_cycle=user_in.billing_cycle.value if user_in.billing_cycle else "weekly",
        is_verified=False,
        status="submitted"
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer
