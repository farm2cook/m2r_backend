from typing import Any, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import models, schemas
from app.api import deps
from app.models.cms import WebPage, BlogPost, Recipe

router = APIRouter()

# --- Web Pages ---

@router.get("/pages", response_model=List[schemas.WebPageOut])
def read_pages(db: Session = Depends(deps.get_db)):
    return db.query(WebPage).all()

@router.post("/pages", response_model=schemas.WebPageOut)
def create_page(
    page_in: schemas.WebPageCreate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = WebPage(**page_in.dict())
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.get("/pages/{page_id}", response_model=schemas.WebPageOut)
def read_page(page_id: int, db: Session = Depends(deps.get_db)):
    """Get page by ID."""
    page = db.query(WebPage).filter(WebPage.id == page_id).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    return page

@router.put("/pages/{page_id}", response_model=schemas.WebPageOut)
def update_page(
    page_id: int,
    page_in: schemas.WebPageUpdate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    """Update a page."""
    page = db.query(WebPage).filter(WebPage.id == page_id).first()
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    
    update_data = page_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(page, field, value)
    
    db.add(page)
    db.commit()
    db.refresh(page)
    return page

# --- Blog Posts ---

@router.get("/blog", response_model=List[schemas.BlogPostOut])
def read_blog_posts(db: Session = Depends(deps.get_db)):
    return db.query(BlogPost).all()

@router.post("/blog", response_model=schemas.BlogPostOut)
def create_blog_post(
    post_in: schemas.BlogPostCreate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = BlogPost(**post_in.dict())
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.get("/blog/{post_id}", response_model=schemas.BlogPostOut)
def read_blog_post(post_id: int, db: Session = Depends(deps.get_db)):
    """Get blog post by ID."""
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    return post

@router.put("/blog/{post_id}", response_model=schemas.BlogPostOut)
def update_blog_post(
    post_id: int,
    post_in: schemas.BlogPostUpdate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    """Update a blog post."""
    post = db.query(BlogPost).filter(BlogPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")
    
    update_data = post_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(post, field, value)
    
    db.add(post)
    db.commit()
    db.refresh(post)
    return post

# --- Recipes ---

@router.get("/recipes", response_model=List[schemas.RecipeOut])
def read_recipes(db: Session = Depends(deps.get_db)):
    return db.query(Recipe).all()

@router.post("/recipes", response_model=schemas.RecipeOut)
def create_recipe(
    recipe_in: schemas.RecipeCreate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = Recipe(**recipe_in.dict())
    db.add(db_obj)
    db.commit()
    db.refresh(db_obj)
    return db_obj

@router.get("/recipes/{recipe_id}", response_model=schemas.RecipeOut)
def read_recipe(recipe_id: int, db: Session = Depends(deps.get_db)):
    """Get recipe by ID."""
    recipe = db.query(Recipe).filter(Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    return recipe

@router.put("/recipes/{recipe_id}", response_model=schemas.RecipeOut)
def update_recipe(
    recipe_id: int,
    recipe_in: schemas.RecipeUpdate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    """Update a recipe."""
    recipe = db.query(Recipe).filter(Recipe.id == recipe_id).first()
    if not recipe:
        raise HTTPException(status_code=404, detail="Recipe not found")
    
    update_data = recipe_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(recipe, field, value)
    
    db.add(recipe)
    db.commit()
    db.refresh(recipe)
    return recipe


# --- DELETE Endpoints ---

@router.delete("/pages/{id}", response_model=schemas.WebPageOut)
def delete_page(
    id: int, 
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = db.query(WebPage).filter(WebPage.id == id).first()
    if not db_obj:
        raise HTTPException(status_code=404, detail="Page not found")
    db.delete(db_obj)
    db.commit()
    return db_obj

@router.delete("/blog/{id}", response_model=schemas.BlogPostOut)
def delete_blog_post(
    id: int, 
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = db.query(BlogPost).filter(BlogPost.id == id).first()
    if not db_obj:
        raise HTTPException(status_code=404, detail="Blog post not found")
    db.delete(db_obj)
    db.commit()
    return db_obj

@router.delete("/recipes/{id}", response_model=schemas.RecipeOut)
def delete_recipe(
    id: int, 
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser)
):
    db_obj = db.query(Recipe).filter(Recipe.id == id).first()
    if not db_obj:
        raise HTTPException(status_code=404, detail="Recipe not found")
    db.delete(db_obj)
    db.commit()
    return db_obj
