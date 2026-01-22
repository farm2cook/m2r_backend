from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import relationship

from app.db.base_class import Base, TimestampMixin

class Invoice(Base, TimestampMixin):
    __tablename__ = "invoices"
    
    id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.id"))
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=True) # Nullable for consolidated invoices
    amount_due = Column(Float, nullable=False)
    due_date = Column(DateTime, nullable=False)
    status = Column(String(50), default="draft") # draft, sent, paid, overdue, void
    pdf_url = Column(String(500), nullable=True)
    stripe_invoice_id = Column(String(255), nullable=True)

    customer = relationship("Customer", back_populates="invoices")
    order = relationship("Order", back_populates="invoices")
