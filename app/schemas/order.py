from typing import Optional, List, Any
from datetime import datetime
from pydantic import BaseModel
from app.models.order import OrderStatus
from app.schemas.customer import Customer as CustomerSchema
from app.schemas.product import Product as ProductSchema

# Shared properties
class OrderItemBase(BaseModel):
    product_id: int
    variant_id: Optional[int] = None # NEW: Selected variant
    quantity: int

class OrderItemCreate(OrderItemBase):
    pass

class OrderItem(OrderItemBase):
    id: int
    order_id: int
    unit_price: float
    total_price: float
    product: Optional[ProductSchema] = None
    # We could also include variant details here if needed
    
    class Config:
        from_attributes = True

class OrderStatusUpdate(BaseModel):
    id: int
    old_status: str
    new_status: str
    changed_at: datetime
    notes: Optional[str] = None

    class Config:
        from_attributes = True

class OrderBase(BaseModel):
    customer_id: int
    location_id: Optional[int] = None
    notes: Optional[str] = None
    payment_terms: Optional[str] = None
    po_number: Optional[str] = None

class OrderCreate(OrderBase):
    items: List[OrderItemCreate]
    promo_code: Optional[str] = None # NEW

class OrderUpdate(BaseModel):
    status: Optional[OrderStatus] = None
    payment_status: Optional[str] = None
    payment_terms: Optional[str] = None
    po_number: Optional[str] = None
    notes: Optional[str] = None

class OrderInDBBase(OrderBase):
    id: int
    total_amount: float
    promotion_id: Optional[int] = None # NEW
    discount_amount: float = 0.0 # NEW
    wallet_amount_used: float = 0.0
    status: OrderStatus
    created_at: datetime
    updated_at: datetime
    payment_status: Optional[str]
    items: List[OrderItem] = []
    customer: Optional[CustomerSchema] = None
    status_updates: List[OrderStatusUpdate] = []

    class Config:
        from_attributes = True

class Order(OrderInDBBase):
    pass
