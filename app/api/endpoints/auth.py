from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.core import security
from app.core.config import settings

router = APIRouter()

@router.post("/login", response_model=schemas.token.Token)
async def login(
    db: Session = Depends(deps.get_db), form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    """
    Unified login for Staff and Partners.
    """
    # 1. Try Staff (User table)
    staff = db.query(models.User).filter(models.User.email == form_data.username).first()
    if staff and security.verify_password(form_data.password, staff.hashed_password):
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
                "full_name": staff.full_name,
                "email": staff.email,
                "role": staff.role,
                "identity_type": "staff",
                "permissions": staff.permissions or []
            }
        }

    # 2. Try Partner (Customer table)
    partner = db.query(models.Customer).filter(models.Customer.email == form_data.username).first()
    if partner and security.verify_password(form_data.password, partner.hashed_password):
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


@router.post("/register", response_model=schemas.customer.Customer)
async def register(
    *,
    db: Session = Depends(deps.get_db),
    user_in: schemas.customer.CustomerRegister,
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
        business_description=user_in.business_description,
        hashed_password=security.get_password_hash(user_in.password),
        customer_type="b2b",
        is_verified=False,
        status="submitted"
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer
