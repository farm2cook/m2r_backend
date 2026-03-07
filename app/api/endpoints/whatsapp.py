from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import PlainTextResponse

import requests
import json
import logging
import traceback

from sqlalchemy.orm import Session
from app.core.config import settings
from app import models, schemas
from app.api import deps
from app.services.whatsapp import whatsapp_service
from app.services.ai_extractor import ai_extractor
from app.services.stock_predictor import stock_predictor
from app.services.pricing import pricing_service

logger = logging.getLogger(__name__)
router = APIRouter()

def send_whatsapp_message(phone: str, body: str):
    """
    Send a message to customer via Meta WhatsApp Cloud API
    """
    if not settings.WHATSAPP_PHONE_NUMBER_ID or not settings.WHATSAPP_ACCESS_TOKEN:
        logger.error("❌ Missing WhatsApp Phone Number ID or Access Token in settings")
        return False
        
    url = f"https://graph.facebook.com/v18.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "to": phone,
        "type": "text",
        "text": {
            "body": body
        }
    }
    
    try:
        # Use sync requests for simpler error handling and logic flow inside a simple sync wrapper
        response = requests.post(url, json=payload, headers=headers)
        if response.status_code == 200:
            logger.info(f"✅ Message sent to {phone}")
            return True
        else:
            logger.error(f"❌ Failed to send message to {phone}: {response.text}")
            return False
            
    except Exception as e:
        logger.error(f"❌ Error sending WhatsApp message: {e}")
        return False


@router.get("/webhook")
def verify_whatsapp_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token")
):
    """
    WhatsApp Cloud API Webhook Verification (Handshake)
    Meta sends this to verify you own the endpoint.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        logger.info("✅ Meta webhook verified successfully")
        return int(hub_challenge)
    
    logger.warning(f"❌ Webhook verification failed. mode={hub_mode}, token={hub_verify_token}")
    raise HTTPException(status_code=403, detail="Verification token mismatch")


@router.post("/webhook")
async def whatsapp_webhook(request: Request, db: Session = Depends(deps.get_db)):
    """
    Receive and process WhatsApp messages from Meta.
    """
    try:
        # STAGE 1: RECEIVE THE DATA
        data = await request.json()
        logger.info(f"✅ Received webhook: {data}")
        
        # STAGE 2: PARSE THE DATA
        entry = data.get("entry", [])
        
        for e in entry:
            for change in e.get("changes", []):
                value = change.get("value", {})
                messages = value.get("messages", [])
                
                # STAGE 3: PROCESS EACH MESSAGE
                for message in messages:
                    from_number = message.get("from")
                    msg_type = message.get("type")
                    
                    logger.info(f"Message from: {from_number}, Type: {msg_type}")
                    
                    # Only process text messages
                    if msg_type != "text":
                        continue
                    
                    body = message.get("text", {}).get("body", "")
                    body_lower = body.strip().lower()
                    
                    logger.info(f"Message text: {body_lower}")
                    
                    # Clean the phone number (remove + if present for DB lookup)
                    clean_phone = from_number.replace("+", "")
                    
                    # STAGE 4: VALIDATE CUSTOMER
                    customer = db.query(models.Customer).filter(
                        models.Customer.phone.ilike(f"%{clean_phone}%")
                    ).first()
                    
                    response_text = ""
                    
                    if not customer:
                        response_text = "🚫 You are not registered. Please contact support to set up your B2B account."
                        
                    # STAGE 5: DETERMINE INTENT AND RESPOND
                    elif "catalog" in body_lower or "list" in body_lower or "products" in body_lower:
                        # SHOW_PRODUCTS
                        products = db.query(models.Product).filter(
                            models.Product.is_active == True
                        ).limit(10).all()
                        
                        if products:
                            response_text = "🥩 *Available Products:*\n\n"
                            for p in products:
                                price = p.wholesale_price if p.wholesale_price else p.price
                                response_text += f"• {p.name}: ${price}/{p.unit} (Stock: {p.stock_quantity})\n"
                            response_text += "\nReply with quantities to order! Example: *I need 5 chicken and 2 ribeye*"
                        else:
                            response_text = "❌ No products available right now."
                    
                    elif "order" in body_lower and any(char.isdigit() for char in body_lower):
                        # CHECK_ORDER_STATUS
                        words = body_lower.split()
                        order_id = None
                        for word in words:
                            # Strip out punctuation to find the pure digit (e.g. "ORDER #123")
                            clean_word = ''.join(filter(str.isdigit, word))
                            if clean_word.isdigit():
                                order_id = int(clean_word)
                                break
                        
                        if order_id:
                            order = db.query(models.Order).filter(
                                models.Order.id == order_id,
                                models.Order.customer_id == customer.id
                            ).first()
                            
                            if order:
                                response_text = f"📦 *Order #{order.id}*\n"
                                response_text += f"Status: {order.status.upper()}\n"
                                response_text += f"Total: ${order.total_amount}\n"
                                if order.created_at:
                                    response_text += f"Date: {order.created_at.strftime('%Y-%m-%d')}"
                            else:
                                response_text = f"❌ Order #{order_id} not found or access denied."
                        else:
                            response_text = "❓ Please provide an order ID. Example: *ORDER 123*"
                    
                    elif "hello" in body_lower or "hi" in body_lower or "help" in body_lower or "menu" in body_lower:
                        # SHOW_HELP
                        response_text = f"👋 Hi {customer.name}!\n\n"
                        response_text += "I can help you with:\n\n"
                        response_text += "📋 *CATALOG* - See available products\n"
                        response_text += "📦 *ORDER <ID>* - Check order status\n"
                        response_text += "💬 Or just tell me what you need!\n\n"
                        response_text += "Example: _I need 5kg chicken and 2 ribeye steaks_"
                    
                    else:
                        # AI ORDER ENTRY (Fallback/Default)
                        # Instead of just a greeting, let's try to process it as an AI order
                        # If the AI extractor returns nothing, we send the default greeting.
                        fallback_resp = handle_ai_fast_order(db, body_lower, customer)
                        response_text = fallback_resp if fallback_resp else f"👋 Hi {customer.name}!\n\nType *CATALOG* to see products\nOr describe what you need to order!"
                    
                    # STAGE 6: SEND RESPONSE
                    if response_text:
                        success = send_whatsapp_message(from_number, response_text)
                        if success:
                            logger.info(f"✅ Sent response to {from_number}")
                        else:
                            logger.error(f"❌ Failed to send to {from_number}")
                            
        # Always return OK to Meta
        return {"status": "ok"}
        
    except Exception as e:
        logger.error(f"❌ Error processing webhook: {e}")
        traceback.print_exc()
        
        # Always return OK even on error
        return {"status": "ok"}


def handle_ai_fast_order(db: Session, msg: str, customer) -> str:
    """
    Helper to process natural language ordering using the existing AI extractor.
    Returns the response string, or None if no items were extracted (falling back to greeting).
    """
    all_products = db.query(models.Product).filter(models.Product.is_active == True).all()
    product_names = [p.name for p in all_products]
    extracted_items = ai_extractor.extract_order_items(msg, product_names)
    
    if not extracted_items:
        return None
        
    total_order_price = 0.0
    order_items_to_create = []
    insufficient_stock_errors = []
    
    for item in extracted_items:
        prod_query = item.get("product", "")
        qty = item.get("quantity", 1)
        
        product = db.query(models.Product).filter(
            (models.Product.name.ilike(f"%{prod_query}%")) & 
            (models.Product.is_active == True)
        ).first()
        
        if not product:
            continue
        
        if product.stock_quantity < qty:
            insufficient_stock_errors.append(f"⚠️ {product.name} (Only {product.stock_quantity} available)")
            continue
            
        unit_price = pricing_service.calculate_unit_price(db, product, customer, qty)
        item_total = unit_price * qty
        
        order_items_to_create.append({
            "product": product,
            "qty": qty,
            "unit_price": unit_price,
            "total": item_total
        })
        total_order_price += item_total

    if order_items_to_create:
        location = db.query(models.Location).filter(
            models.Location.customer_id == customer.id,
            models.Location.is_active == True
        ).order_by(models.Location.is_default.desc()).first()
        
        new_order = models.Order(
            customer_id=customer.id,
            total_amount=total_order_price,
            status=models.OrderStatus.PENDING,
            notes="Ordered via WhatsApp Natural Language",
            location_id=location.id if location else None
        )
        db.add(new_order)
        db.flush()
        
        confirmation_lines = []
        for data in order_items_to_create:
            p = data["product"]
            new_item = models.OrderItem(
                order_id=new_order.id,
                product_id=p.id,
                quantity=data["qty"],
                unit_price=data["unit_price"],
                total_price=data["total"]
            )
            p.stock_quantity -= data["qty"]
            db.add(new_item)
            db.add(p)
            confirmation_lines.append(f"• {p.name}: {data['qty']} {p.unit}")
        
        db.commit()
        
        resp = f"✅ *Order #{new_order.id} Confirmed!*\n\n" + "\n".join(confirmation_lines) + f"\n\n*Total: ${total_order_price}*"
        if insufficient_stock_errors:
            resp += "\n\n*Items skipped due to stock:*\n" + "\n".join(insufficient_stock_errors)
        return resp
        
    elif insufficient_stock_errors:
        return "❌ Could not place order due to stock issues:\n" + "\n".join(insufficient_stock_errors)
        
    return None


@router.post("/send-message")
def manual_send_whatsapp_message(
    to: str, 
    body: str,
    current_user: Any = Depends(deps.get_current_active_user)
):
    """
    Manually send a WhatsApp message (Admin/Staff only)
    """
    if getattr(current_user, "identity_type", None) != "staff":
        raise HTTPException(status_code=403, detail="Only staff can send manual messages")
    
    success = send_whatsapp_message(to, body)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to send message")
    return {"status": "success"}
