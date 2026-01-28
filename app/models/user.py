from sqlalchemy import Boolean, Column, Integer, String, JSON
from sqlalchemy.orm import relationship

from app.db.base_class import Base, TimestampMixin

class User(Base, TimestampMixin):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(255), index=True)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean(), default=True)
    is_superuser = Column(Boolean(), default=False)
    role = Column(String(50), default="staff") # admin, manager
    
    # Permissions for internal management
    permissions = Column(JSON, nullable=True) # List of strings e.g. ["orders.view", "products.manage"]

    # No B2B fields here. Management only.
