from typing import Any

from fastapi import APIRouter, Form, Depends, HTTPException
from twilio.twiml.messaging_response import MessagingResponse
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.services.whatsapp import whatsapp_service
from app.services.ai_extractor import ai_extractor
from app.services.whatsapp import whatsapp_service
from app.services.ai_extractor import ai_extractor
from app.services.stock_predictor import stock_predictor
from app.services.pricing import pricing_service

router = APIRouter()

@router.post("/webhook")
async def whatsapp_webhook(
    Body: str = Form(...), 
    From: str = Form(...),
    db: Session = Depends(deps.get_db)
):
    """
    Receive WhatsApp messages and handle basic commands.
    """
    try:
        resp = MessagingResponse()
        msg = Body.lower().strip()
        phone = From.replace("whatsapp:", "")
        
        # 1. Identify Customer
        customer = db.query(models.Customer).filter(models.Customer.phone == phone).first()
        
        if not customer:
            resp.message("🚫 Number not registered. Please contact support to set up your B2B account.")
            return str(resp)

        # 2. Logic Router
        response_text = ""
        
        if "catalog" in msg:
            # Fetch top products for catalog
            products = db.query(models.Product).filter(models.Product.is_active == True).limit(10).all()
            if products:
                response_text = "🥩 *Available Products*\n\n"
                for p in products:
                    response_text += f"• *{p.name}*: ${p.wholesale_price or p.price}/{p.unit} (Stock: {p.stock_quantity})\n"
                response_text += "\nReply naturally (e.g., 'I want 5 chicken and 2 ribeyes') to place an order."
            else:
                response_text = "Catalog is currently unavailable."
        
        elif "order" in msg and len(msg.split()) == 2 and msg.split()[1].isdigit():
            # CASE: ORDER STATUS (Existing Logic)
            order_id = int(msg.split()[1])
            order = db.query(models.Order).filter(models.Order.id == order_id).first()
            if order:
                if customer and order.customer_id != customer.id:
                    response_text = "🚫 Order not found or access denied."
                else:
                    response_text = f"📦 *Order #{order.id}*\nStatus: {order.status.upper()}\nTotal: ${order.total_amount}"
            else:
                response_text = f"🚫 Order #{order_id} not found."

        else:
            # CASE: AI EXTRACTION (New Logic)
            # Fetch products for context
            all_products = db.query(models.Product).filter(models.Product.is_active == True).all()
            product_names = [p.name for p in all_products]
            
            extracted_items = ai_extractor.extract_order_items(msg, product_names)
            
            if extracted_items:
                total_order_price = 0.0
                order_items_to_create = []
                insufficient_stock_errors = []
                
                for item in extracted_items:
                    prod_query = item.get("product", "")
                    qty = item.get("quantity", 1)
                    
                    # Match product (fuzzy-ish via ilike)
                    product = db.query(models.Product).filter(
                        (models.Product.name.ilike(f"%{prod_query}%")) & 
                        (models.Product.is_active == True)
                    ).first()
                    
                    if not product:
                        continue # Skip products not found
                    
                    if product.stock_quantity < qty:
                        insufficient_stock_errors.append(f"⚠️ {product.name} (Only {product.stock_quantity} available)")
                        continue
                        
                    # Calculate price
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
                    # 1. Resolve Location (Default or First)
                    location = db.query(models.Location).filter(
                        models.Location.customer_id == customer.id,
                        models.Location.is_active == True
                    ).order_by(models.Location.is_default.desc()).first()
                    
                    location_id = location.id if location else None

                    # 2. Create the order
                    new_order = models.Order(
                        customer_id=customer.id,
                        total_amount=total_order_price,
                        status=models.OrderStatus.PENDING,
                        notes="Ordered via WhatsApp AI",
                        location_id=location_id
                    )
                    db.add(new_order)
                    db.flush()
                    
                    confirmation_lines = []
                    low_stock_warnings = []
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
                        
                        # Check Stock Health
                        prediction = stock_predictor.predict_days_remaining(db, p.id)
                        if prediction["days_remaining"] <= 3:
                            low_stock_warnings.append(f"⚠️ Low Stock Alert: {p.name} (~{prediction['days_remaining']} days left)")
                    
                    db.commit()
                    
                    response_text = f"✅ *Order #{new_order.id} Confirmed!*\n\n" + "\n".join(confirmation_lines) + f"\n\n*Total: ${total_order_price}*"
                    
                    if low_stock_warnings:
                        response_text += "\n\n*Procurement Notice:*\n" + "\n".join(low_stock_warnings)
                        
                    if insufficient_stock_errors:
                        response_text += "\n\n*Items skipped due to stock:*\n" + "\n".join(insufficient_stock_errors)
                
                elif insufficient_stock_errors:
                    response_text = "❌ Could not place order due to stock issues:\n" + "\n".join(insufficient_stock_errors)
                else:
                    # AI might have returned items that didn't match any DB products
                    response_text = "❓ I understood you want to order, but I couldn't find those products in our catalog. Type 'CATALOG' to see available items."
            
            else:
                # FALLBACK: Greeting or General Help
                name = customer.name if customer else "there"
                response_text = f"👋 Hello {name}!\n\nI can help you order naturally. Just type what you need, e.g.:\n_'Send me 10lb chicken and 5 ribeyes'_"
                response_text += "\n\n*Other Commands:*\n• CATALOG: See products\n• ORDER <ID>: Check status"
        
        resp.message(response_text)
    except Exception as e:
        import traceback
        traceback.print_exc()
        resp = MessagingResponse()
        resp.message(f"⚠️ System Error: {str(e)}")
        
    return str(resp)

@router.post("/send-message")
def send_whatsapp_message(
    to: str, 
    body: str,
    current_user: Any = Depends(deps.get_current_active_user)
):
    """
    Manually send a WhatsApp message (Admin/Staff only)
    """
    if getattr(current_user, "identity_type", None) != "staff":
        raise HTTPException(status_code=403, detail="Only staff can send manual messages")
    
    success = whatsapp_service.send_message(to, body)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to send message")
    return {"status": "success"}

