from typing import Optional
from datetime import datetime
from pydantic import BaseModel

class ConfigUpdate(BaseModel):
    key: str
    value: str
    description: Optional[str] = None

class ConfigOut(BaseModel):
    key: str
    value: str
    description: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ShippingMethodBase(BaseModel):
    name: str
    price: float
    is_active: bool = True
    estimated_days: Optional[int] = 3

class ShippingMethodCreate(ShippingMethodBase):
    pass

class ShippingMethodUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    is_active: Optional[bool] = None
    estimated_days: Optional[int] = None

class ShippingMethodOut(ShippingMethodBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# --- Delivery Zones ---
class DeliveryZoneBase(BaseModel):
    name: str
    zip_codes: str
    fee: float = 0.0

class DeliveryZoneCreate(DeliveryZoneBase):
    pass

class DeliveryZoneUpdate(BaseModel):
    name: Optional[str] = None
    zip_codes: Optional[str] = None
    fee: Optional[float] = None

class DeliveryZoneOut(DeliveryZoneBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
