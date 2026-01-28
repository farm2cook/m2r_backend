from typing import Optional
from pydantic import BaseModel
from datetime import datetime

class ContentBase(BaseModel):
    title: str
    slug: str
    content: Optional[str] = None
    is_published: bool = True

class WebPageCreate(ContentBase):
    pass

class WebPageUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    content: Optional[str] = None
    is_published: Optional[bool] = None

class WebPageOut(ContentBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class BlogPostCreate(ContentBase):
    author_id: Optional[int] = None
    image_url: Optional[str] = None

class BlogPostUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    content: Optional[str] = None
    is_published: Optional[bool] = None
    author_id: Optional[int] = None
    image_url: Optional[str] = None

class BlogPostOut(ContentBase):
    id: int
    author_id: Optional[int]
    image_url: Optional[str]
    created_at: datetime
    
    class Config:
        from_attributes = True

class RecipeSchemaBase(BaseModel):
    title: str
    description: Optional[str] = None
    ingredients: Optional[str] = None
    instructions: Optional[str] = None
    image_url: Optional[str] = None
    is_active: bool = True

class RecipeCreate(RecipeSchemaBase):
    pass

class RecipeUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    ingredients: Optional[str] = None
    instructions: Optional[str] = None
    image_url: Optional[str] = None
    is_active: Optional[bool] = None

class RecipeOut(RecipeSchemaBase):
    id: int
    
    class Config:
        from_attributes = True
