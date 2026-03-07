"""
FastAPI Main Application
B2B Meat Ordering Platform
"""
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from mangum import Mangum

from app.api import api_router
from app.core.config import settings
from app.db import base # Register all models
from app.db.session import SessionLocal, engine
from app.features.cms.models.cms import WebPage, BlogPost, Recipe, LegalDocument
import asyncio
from datetime import datetime

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# --- Consolidated CORS Middleware ---
# This middleware handles CORS for all incoming requests, including preflight (OPTIONS).
# It's more flexible than the standard CORSMiddleware, which is necessary for 
# Flutter's dynamic ports during development.
@app.middleware("http")
async def cors_handler(request, call_next):
    origin = request.headers.get("Origin")
    
    # Handle preflight requests
    if request.method == "OPTIONS":
        response = Response(status_code=200)
    else:
        response = await call_next(request)
    
    if origin:
        is_local = "localhost" in origin or "127.0.0.1" in origin
        allowed = [str(o) for o in settings.BACKEND_CORS_ORIGINS]
        is_prod = origin == "https://api.digitaltechs.in" or origin in allowed
        
        # If it's a local origin or whitelisted production origin
        if is_local or is_prod or "*" in allowed:
            # We must set these headers to allow the browser to complete the request
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Access-Control-Allow-Methods"] = "DELETE, GET, HEAD, OPTIONS, PATCH, POST, PUT"
            response.headers["Access-Control-Allow-Headers"] = "Authorization, Content-Type, Accept, Origin, X-Requested-With, X-CSRF-Token"
            response.headers["Access-Control-Expose-Headers"] = "*"
            
    return response

@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    # Only set CSP if not already present
    if "Content-Security-Policy" not in response.headers:
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; connect-src *;"
    return response

# Standard middleware as a fallback for simple cases
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False, # Wildcard cannot use credentials
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API router
@api_router.get("/health", tags=["health"])
async def api_health():
    return {"status": "healthy", "service": "api_v1"}

app.include_router(api_router, prefix=settings.API_V1_STR)

from fastapi import Request, Query as QueryParam
from fastapi.responses import PlainTextResponse
import logging

logger = logging.getLogger(__name__)

# ─── Meta WhatsApp Cloud API Webhook (Root-Level) ──────────────────────
# These must be at /webhook (not under /api/v1) for Meta verification.

@app.get("/webhook")
async def meta_webhook_verify(
    request: Request,
):
    """
    WhatsApp Cloud API Webhook Verification (GET).
    Meta sends hub.mode, hub.verify_token, hub.challenge as query params.
    Must return the challenge value as plain text to confirm.
    """
    hub_mode = request.query_params.get("hub.mode")
    hub_verify_token = request.query_params.get("hub.verify_token")
    hub_challenge = request.query_params.get("hub.challenge")

    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info("✅ Meta webhook verified successfully")
        return PlainTextResponse(content=hub_challenge, status_code=200)

    logger.warning(f"❌ Webhook verification failed. mode={hub_mode}, token={hub_verify_token}")
    return PlainTextResponse(content="Forbidden", status_code=403)


import httpx

@app.post("/webhook")
async def meta_webhook_receive(request: Request):
    """
    Receive incoming WhatsApp messages from Meta Cloud API (POST) and auto-reply.
    """
    try:
        data = await request.json()
        logger.info(f"📩 WhatsApp webhook received: {data}")

        if data.get("object") == "whatsapp_business_account":
            entry = data.get("entry", [])[0]
            changes = entry.get("changes", [])[0]
            value = changes.get("value", {})
            
            if "messages" in value:
                message = value["messages"][0]
                from_number = message["from"]
                msg_text = message.get("text", {}).get("body", "")
                
                logger.info(f"💬 Message from {from_number}: {msg_text}")
                
                # Send auto-reply
                reply_text = f"Hello! You said: {msg_text}"
                await send_whatsapp_message(from_number, reply_text)

    except Exception as e:
        logger.error(f"Error processing webhook: {e}")

    # Always return 200 to Meta (required)
    return {"status": "ok"}


# ✅ Send Message Function
async def send_whatsapp_message(to: str, text: str):
    url = f"https://graph.facebook.com/v22.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text}
    }
    async with httpx.AsyncClient() as client:
        response = await client.post(url, json=payload, headers=headers)
        logger.info(f"Sent reply: {response.json()}")


# ─── Static Files ──────────────────────────────────────────────────────
from fastapi.staticfiles import StaticFiles
import os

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
    # Only run startup tasks if not in a test environment
    if "pytest" in os.environ.get("PYTEST_CURRENT_TEST", "") or os.environ.get("TESTING"):
        print("Skipping background tasks in test environment.")
        return

    # Automatically create missing tables
    try:
        from app.db.base import Base
        Base.metadata.create_all(bind=engine)
        print("Database tables initialized successfully.")
    except Exception as e:
        print(f"Error initializing database tables: {e}")
        
    asyncio.create_task(scheduled_publisher_task())
