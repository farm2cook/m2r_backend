from sqlalchemy import Column, Integer, String, Boolean, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.db.base_class import Base, TimestampMixin
from datetime import datetime

class WebPage(Base, TimestampMixin):
    __tablename__ = "web_pages"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), index=True)
    slug = Column(String(255), unique=True, index=True)
    content = Column(Text) # HTML content
    is_published = Column(Boolean, default=False)

class BlogPost(Base, TimestampMixin):
    __tablename__ = "blog_posts"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), index=True)
    slug = Column(String(255), unique=True, index=True)
    content = Column(Text)
    author_id = Column(Integer, ForeignKey("users.id"))
    is_published = Column(Boolean, default=False)
    image_url = Column(String(500), nullable=True)
    
    author = relationship("User")

class Recipe(Base, TimestampMixin):
    __tablename__ = "recipes"
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(255), index=True)
    description = Column(Text)
    ingredients = Column(Text) # JSON or Text
    instructions = Column(Text)
    image_url = Column(String(500), nullable=True)
    is_active = Column(Boolean, default=True)
