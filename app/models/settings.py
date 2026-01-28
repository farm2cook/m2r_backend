from sqlalchemy import Column, Integer, String, Boolean, Float, Text
from app.db.base_class import Base, TimestampMixin

class Configuration(Base, TimestampMixin):
    __tablename__ = "configurations"
    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(255), unique=True, index=True)
    value = Column(String(500))
    description = Column(String(500), nullable=True)

class ShippingMethod(Base, TimestampMixin):
    __tablename__ = "shipping_methods"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), index=True)
    description = Column(String(500), nullable=True)
    price = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    estimated_days = Column(Integer, default=3)

class DeliveryZone(Base, TimestampMixin):
    __tablename__ = "delivery_zones"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), index=True) # e.g., "Chicago Metro"
    zip_codes = Column(Text) # Comma separated list of zips
    fee = Column(Float, default=0.0)
