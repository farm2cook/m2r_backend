"""
FastAPI Main Application
B2B Meat Ordering Platform
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from mangum import Mangum

from app.api import api_router
from app.core.config import settings
from app.db import base # Register all models
from app.db.session import SessionLocal
from app.features.cms.models.cms import WebPage, BlogPost, Recipe, LegalDocument
import asyncio
from datetime import datetime

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# Set up CORS
origins = [str(origin) for origin in settings.BACKEND_CORS_ORIGINS]
if "*" in origins:
    # When allow_credentials=True, origins cannot be ['*']. 
    # Must be explicit or we need to handle it per-request.
    origins = [
        "http://localhost:5000",
        "http://localhost:8000",
        "http://localhost:3000",
        "http://127.0.0.1:5000",
        "http://127.0.0.1:8000",
        "http://127.0.0.1:3000",
        "https://api.digitaltechs.in",
    ]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# Add GZip compression for large JSON responses
app.add_middleware(GZipMiddleware, minimum_size=1000)

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    # Allow cross-origin API connections from any frontend origin
    response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src *;"
    return response

# Include API router
@api_router.get("/health", tags=["health"])
async def api_health():
    return {"status": "healthy", "service": "api_v1"}

app.include_router(api_router, prefix=settings.API_V1_STR)

from fastapi.staticfiles import StaticFiles
import os

# Mount static directory for local image serving
# Mount static directory for local image serving
static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/")
async def root():
    return {
        "message": "B2B Meat Platform API",
        "version": settings.VERSION,
        "docs": f"{settings.API_V1_STR}/docs"
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

# Lambda handler
handler = Mangum(app)

async def scheduled_publisher_task():
    while True:
        try:
            db = SessionLocal()
            now = datetime.utcnow()
            
            # WebPages
            db.query(WebPage).filter(WebPage.status == "scheduled", WebPage.scheduled_publish_at <= now, WebPage.is_deleted == False).update({
                "status": "published", "is_published": True, "published_at": now
            }, synchronize_session=False)
            
            # BlogPosts
            db.query(BlogPost).filter(BlogPost.status == "scheduled", BlogPost.scheduled_publish_at <= now, BlogPost.is_deleted == False).update({
                "status": "published", "is_published": True, "published_at": now
            }, synchronize_session=False)

            # Recipes
            db.query(Recipe).filter(Recipe.status == "scheduled", Recipe.scheduled_publish_at <= now, Recipe.is_deleted == False).update({
                "status": "published", "is_published": True, "published_at": now
            }, synchronize_session=False)

            # Legal Docs
            docs_to_publish = db.query(LegalDocument).filter(LegalDocument.status == "scheduled", LegalDocument.scheduled_effective_date <= now).all()
            for doc in docs_to_publish:
                doc.status = "published"
                doc.is_current = True
                doc.published_at = now
                db.query(LegalDocument).filter(LegalDocument.document_type == doc.document_type, LegalDocument.id != doc.id).update({"is_current": False})
                db.add(doc)

            db.commit()
            db.close()
            
        except Exception as e:
            print(f"Error in scheduled CMS publisher task: {e}")
            if 'db' in locals():
                db.close()
        
        await asyncio.sleep(60) # Poll every 60 seconds

@app.on_event("startup")
async def startup_event():
    asyncio.create_task(scheduled_publisher_task())
