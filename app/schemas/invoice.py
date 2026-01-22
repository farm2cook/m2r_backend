from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel

class InvoiceBase(BaseModel):
    customer_id: int
    order_id: Optional[int] = None
    amount_due: float
    due_date: datetime
    status: Optional[str] = "draft"
    pdf_url: Optional[str] = None

class InvoiceCreate(InvoiceBase):
    pass

class InvoiceUpdate(BaseModel):
    status: Optional[str] = None
    pdf_url: Optional[str] = None
    stripe_invoice_id: Optional[str] = None

class InvoiceInDBBase(InvoiceBase):
    id: int
    created_at: datetime
    updated_at: datetime
    stripe_invoice_id: Optional[str] = None

    class Config:
        from_attributes = True

class Invoice(InvoiceInDBBase):
    pass
