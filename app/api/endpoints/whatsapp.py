from typing import Any
from fastapi import APIRouter, Form, Depends, HTTPException, Query
from twilio.twiml.messaging_response import MessagingResponse
from sqlalchemy.orm import Session
from app.core.config import settings

from app import models, schemas
from app.api import deps
from app.services.whatsapp import whatsapp_service
from app.services.ai_extractor import ai_extractor
from app.services.stock_predictor import stock_predictor
from app.services.pricing import pricing_service

router = APIRouter()

@router.get("/webhook")
def verify_whatsapp_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token")
):
    """
    WhatsApp Cloud API Webhook Verification (Handshake)
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return int(hub_challenge)
    raise HTTPException(status_code=403, detail="Verification token mismatch")

@router.post("/webhook")
def whatsapp_webhook(
    Body: str = Form(None), 
    From: str = Form(None),
    data: dict = None, 
    db: Session = Depends(deps.get_db)
):
    """
    Receive WhatsApp messages and handle basic commands.
    Supports both Twilio (Form) and Meta Cloud API (JSON).
    """
    try:
        # Handle Meta JSON payload
        if data and "entry" in data:
            try:
                # Meta structure: entry[0].changes[0].value.messages[0]
                value = data["entry"][0]["changes"][0]["value"]
                if "messages" in value:
                    message = value["messages"][0]
                    From = message["from"]
                    if message["type"] == "text":
                        Body = message["text"]["body"]
                    elif message["type"] == "button":
                        Body = message["button"]["text"]
            except (KeyError, IndexError):
                pass

        if not Body or not From:
            return {"status": "ignored"}

        resp = MessagingResponse()
        msg = Body.lower().strip()
        phone = From.replace("whatsapp:", "").replace("+", "")
        
        # 1. Identify Customer
        customer = db.query(models.Customer).filter(models.Customer.phone.ilike(f"%{phone}%")).first()
        
        if not customer:
            resp.message("🚫 Number not registered. Please contact support to set up your B2B account.")
            return str(resp)

        # 2. Get or Create Session
        session = db.query(models.WhatsAppSession).filter(models.WhatsAppSession.phone == phone).first()
        if not session:
            session = models.WhatsAppSession(phone=phone, state="START", context={})
            db.add(session)
            db.flush()

        # 3. Logic Router (State Machine)
        response_text = ""
        
        # Handle "Back" or "Restart" commands
        if msg in ["hi", "hello", "menu", "start"]:
            session.state = "MAIN_MENU"
            session.context = {}
            db.add(session)
            db.commit()
            
            response_text = f"👋 Hello {customer.name}!\nWelcome to Farm2Cook B2B.\n\n*Main Menu:*\n1. 🥩 Shop Now\n2. 📦 My Orders\n3. 📄 View Bill\n4. 📞 Support\n\nReply with a number or type what you need!"
            resp.message(response_text)
            return str(resp)

        # Handle BILL command directly
        if msg == "bill" or "3" == msg:
            invoice = db.query(models.Invoice).filter(
                models.Invoice.customer_id == customer.id
            ).order_by(models.Invoice.created_at.desc()).first()
            
            if invoice:
                response_text = f"📄 *Your Latest Invoice (#{invoice.id})*\n\n"
                response_text += f"• Amount Due: ${invoice.amount_due}\n"
                response_text += f"• Due Date: {invoice.due_date.strftime('%Y-%m-%d')}\n"
                response_text += f"• Status: {invoice.status.upper()}\n"
                if invoice.pdf_url:
                    response_text += f"\n🔗 View PDF: {invoice.pdf_url}"
                
                # Also list latest order items if linked
                if invoice.order:
                    response_text += "\n\n*Items:*\n"
                    for item in invoice.order.items:
                        response_text += f"• {item.product.name}: {item.quantity} {item.product.unit}\n"
            else:
                response_text = "You don't have any invoices yet."
            
            resp.message(response_text)
            return str(resp)

        if session.state == "MAIN_MENU":
            if "1" in msg or "shop" in msg:
                categories = db.query(models.Category).filter(models.Category.is_active == True).all()
                if categories:
                    session.state = "SELECTING_CATEGORY"
                    db.add(session)
                    db.commit()
                    response_text = "🥩 *Select a Category:*\n\n"
                    for idx, cat in enumerate(categories, 1):
                        response_text += f"{idx}. {cat.name}\n"
                    response_text += "\nReply with the category number."
                else:
                    response_text = "Sorry, no categories available right now."
            elif "2" in msg or "order" in msg:
                orders = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.created_at.desc()).limit(3).all()
                if orders:
                    response_text = "📦 *Your Recent Orders:*\n\n"
                    for o in orders:
                        response_text += f"• Order #{o.id}: {o.status.upper()} (${o.total_amount})\n"
                else:
                    response_text = "You haven't placed any orders yet."
            elif "3" in msg or "support" in msg:
                response_text = "📞 Our support team is available at +1-XXX-XXX-XXXX. How can we help you today?"
            else:
                # Fallback to AI extraction if not a menu choice
                return handle_ai_fallback(db, msg, customer, session, resp)

        elif session.state == "SELECTING_CATEGORY":
            categories = db.query(models.Category).filter(models.Category.is_active == True).all()
            selected_cat = None
            if msg.isdigit():
                idx = int(msg) - 1
                if 0 <= idx < len(categories):
                    selected_cat = categories[idx]
            else:
                for cat in categories:
                    if cat.name.lower() in msg:
                        selected_cat = cat
                        break
            
            if selected_cat:
                products = db.query(models.Product).filter(
                    models.Product.category_id == selected_cat.id,
                    models.Product.is_active == True
                ).limit(10).all()
                
                if products:
                    session.state = "SELECTING_PRODUCT"
                    session.context = {"category_id": selected_cat.id}
                    db.add(session)
                    db.commit()
                    response_text = f"🥩 *{selected_cat.name} Products:*\n\n"
                    for idx, p in enumerate(products, 1):
                        response_text += f"{idx}. {p.name} (${p.wholesale_price or p.price}/{p.unit})\n"
                    response_text += "\nReply with the product number to order."
                else:
                    response_text = f"No products found in {selected_cat.name}. Type 'MENU' to go back."
            else:
                response_text = "Invalid selection. Please choose a category number or type 'MENU'."

        elif session.state == "SELECTING_PRODUCT":
            cat_id = session.context.get("category_id")
            products = db.query(models.Product).filter(
                models.Product.category_id == cat_id,
                models.Product.is_active == True
            ).limit(10).all()
            
            selected_prod = None
            if msg.isdigit():
                idx = int(msg) - 1
                if 0 <= idx < len(products):
                    selected_prod = products[idx]
            
            if selected_prod:
                session.state = "QUANTITY"
                new_context = session.context.copy() if session.context else {}
                new_context["product_id"] = selected_prod.id
                session.context = new_context
                db.add(session)
                db.commit()
                response_text = f"How many {selected_prod.unit} of *{selected_prod.name}* would you like to order?"
            else:
                response_text = "Invalid selection. Please choose a product number or type 'MENU'."

        elif session.state == "QUANTITY":
            qty = 0
            try:
                # Try to extract number from msg
                qty_str = "".join(filter(str.isdigit, msg))
                if qty_str:
                    qty = int(qty_str)
            except:
                pass
            
            if qty > 0:
                product_id = session.context.get("product_id")
                product = db.query(models.Product).filter(models.Product.id == product_id).first()
                
                if product:
                    # Clear session or update for multi-item (for now, single item order for simplicity)
                    session.state = "MAIN_MENU"
                    session.context = {}
                    db.add(session)
                    
                    # Call existing order creation logic (simplified here)
                    return create_whatsapp_order(db, product, qty, customer, resp)
                else:
                    response_text = "Product not found. Type 'MENU' to restart."
            else:
                response_text = "Please enter a valid quantity (number)."

        else:
            # Fallback for unknown state or direct AI ordering
            return handle_ai_fallback(db, msg, customer, session, resp)

        resp.message(response_text)
        db.commit()
    except Exception as e:
        import traceback
        traceback.print_exc()
        db.rollback()
        resp = MessagingResponse()
        resp.message(f"⚠️ System Error: {str(e)}")
        
    return str(resp)

def handle_ai_fallback(db, msg, customer, session, resp):
    # Existing AI logic refactored into a helper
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
            response_text = "❓ I understood you want to order, but I couldn't find those products in our catalog. Type 'MENU' to see available options."
    
    else:
        # Greeting or General Help
        name = customer.name if customer else "there"
        response_text = f"👋 Hello {name}!\n\nI can help you order naturally. Just type what you need, e.g.:\n_'Send me 10lb chicken and 5 ribeyes'_"
        response_text += "\n\n*Other Commands:*\n• MENU: Show interactive menu\n• STATUS <ID>: Check order status"

    resp.message(response_text)
    return str(resp)

def create_whatsapp_order(db, product, qty, customer, resp):
    # Simplified version of the order creation logic
    if product.stock_quantity < qty:
        resp.message(f"❌ Sorry, only {product.stock_quantity} {product.unit} of {product.name} left.")
        return str(resp)
    
    # Calculate price
    unit_price = pricing_service.calculate_unit_price(db, product, customer, qty)
    total_price = unit_price * qty
    
    # Resolve Location
    location = db.query(models.Location).filter(
        models.Location.customer_id == customer.id,
        models.Location.is_active == True
    ).order_by(models.Location.is_default.desc()).first()
    
    new_order = models.Order(
        customer_id=customer.id,
        total_amount=total_price,
        status=models.OrderStatus.PENDING,
        notes="Ordered via WhatsApp Menu",
        location_id=location.id if location else None
    )
    db.add(new_order)
    db.flush()
    
    new_item = models.OrderItem(
        order_id=new_order.id,
        product_id=product.id,
        quantity=qty,
        unit_price=unit_price,
        total_price=total_price
    )
    product.stock_quantity -= qty
    db.add(new_item)
    db.add(product)
    db.commit()
    
    resp.message(f"✅ *Order #{new_order.id} Confirmed!*\n\n• {product.name}: {qty} {product.unit}\n\n*Total: ${total_price}*")
    return str(resp)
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

