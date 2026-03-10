import httpx
import json
import traceback
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from app.api import deps
from app.core.config import settings
from app import models
from app.services.whatsapp import whatsapp_service
from app.services.pdf_generator import pdf_generator
from app.services.scheduler import notification_scheduler

router = APIRouter()

# ---------------------------------------------------------------------------
# LANGUAGE STRINGS
# ---------------------------------------------------------------------------
STRINGS = {
    "en": {
        "welcome": "Welcome to Meat2Restaurant. I am your Order Assistant. I will help you browse fresh meat products and place your order.",
        "welcome_back": "👋 Welcome back, {name}!\nYour store: {store} ✅",
        "smart_reorder_prompt": "⚡ *Quick Reorder Available!*\nYour top items:\n{top_items}\nTotal: ${total}\n\nWould you like to order these again?",
        "catalogue_header": "🌿 *{store} Catalogue*\nTap an item below to add 1 box (40 lbs) to your cart.",
        "qty_prompt": "📦 *{name}*\n1 Box = 40 lbs\nPrice: ${box_price:.2f}/box\n\nHow many boxes would you like?",
        "qty_control": "🛍️ *{name}*\n━━━━━━━━━━━━━━━━━━━━\nSelected: *{qty} boxes* ({weight} lbs)\nTotal: *${total:.2f}*",
        "cart_header": "🛒 *Your Cart - {store}*\n━━━━━━━━━━━━━━━━━━━━",
        "cart_footer": "\n━━━━━━━━━━━━━━━━━━━━\n📦 Total: {count} items ({weight} lbs)\n💰 Total: *${total:.2f}*",
        "select_delivery_type": "🚚 *Order Fulfillment*\nHow would you like to receive your order?",
        "select_pickup_time": "⏰ *Select Pickup Time*\nChoose a slot from the list below for {store}:",
        "payment_selection": "💳 *Payment Method*\nSelect your preferred payment option:",
        "payment_ready": "✅ *Order Ready!*\nOrder ID: {order_id}\nTotal: ${total}\n\nPlease complete payment using the link below:\n🔗 {link}",
        "order_confirmed_header": "🎉 *Order Confirmed!*",
        "order_confirmed_footer": "━━━━━━━━━━━━━━━━━━━━\n🆔 Order: *{order_id}*\n📍 Store: {store}\n⏰ {type}: {time}\n👤 Name: {name}\n💰 Paid: ${total}\n\n📄 Your PDF invoice is attached below.",
        "order_cancelled": "❌ Order has been cancelled.",
        "error_generic": "⚠️ Something went wrong. Type 'Hi' to restart.",
        "btn_catalog": "🛒 Browse Products",
        "btn_view_cart": "🛍️ View Cart",
        "btn_help": "❓ Help",
    }
}

def t(lang, key, **kwargs):
    """Get translated string"""
    s = STRINGS.get(lang, STRINGS["en"]).get(key, STRINGS["en"].get(key, key))
    return s.format(**kwargs) if kwargs else s


# ---------------------------------------------------------------------------
# STORES
# ---------------------------------------------------------------------------
# CRITICAL: Max length for list rows is 24 characters!
STORES = [
    "Dallas, TX",
    "Austin, TX",
]


# ---------------------------------------------------------------------------
# SESSION MANAGEMENT
# ---------------------------------------------------------------------------
_sessions = {}

def get_session(phone: str) -> dict:
    if phone not in _sessions:
        _sessions[phone] = {
            "state": "welcome",
            "lang": "en",
            "store": None,
            "cart": [],
            "checkout": {},
            "browse_cat": None,
            "browse_page": 0,
            "pending_item": None,
            "last_order_id": None,
        }
    return _sessions[phone]

def save_session(phone: str, session: dict):
    _sessions[phone] = session

def clear_session(phone: str):
    _sessions[phone] = {
        "state": "welcome",
        "lang": "en",
        "store": None,
        "cart": [],
        "checkout": {},
        "browse_cat": None,
        "browse_page": 0,
        "pending_item": None,
        "last_order_id": None,
    }


# ---------------------------------------------------------------------------
# WHATSAPP SENDING HELPERS
# ---------------------------------------------------------------------------
BASE_URL = "https://graph.facebook.com/v18.0"

def _post(payload: dict) -> dict:
    url = f"{BASE_URL}/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    try:
        r = httpx.post(url, json=payload, headers=headers, timeout=15)
        print(f"[WA] {r.status_code}: {r.text[:200]}")
        return r.json()
    except Exception as e:
        print(f"[WA ERROR] {e}")
        return {}


def send_text(to: str, text: str):
    return _post({
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text, "preview_url": False},
    })


def send_buttons(to: str, body: str, buttons: list, footer: str = ""):
    btns = [{"type": "reply", "reply": {"id": b["id"], "title": b["title"][:20]}} for b in buttons[:3]]
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "action": {"buttons": btns},
        },
    }
    if footer:
        payload["interactive"]["footer"] = {"text": footer[:60]}
    return _post(payload)


def send_list(to: str, header: str, body: str, button_label: str, sections: list, footer: str = ""):
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "header": {"type": "text", "text": header[:60]},
            "body": {"text": body},
            "action": {"button": button_label[:20], "sections": sections},
        },
    }
    if footer:
        payload["interactive"]["footer"] = {"text": footer[:60]}
    return _post(payload)


def send_product_card(to: str, name: str, description: str, price: float, product_id: str, emoji: str = "🥩", image_url: str = None):
    body = f"{emoji} *{name}*\n{description}\n\n💰 *${price:.2f}*"
    btns = [{"type": "reply", "reply": {"id": f"add_{product_id}", "title": "＋ Add to Cart"}}]
    
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "button",
            "body": {"text": body},
            "footer": {"text": "✅ Zabiha Halal Certified"},
            "action": {"buttons": btns},
        },
    }
    
    # Optional image header for polished UI
    if image_url and image_url.startswith("http"):
        payload["interactive"]["header"] = {
            "type": "image",
            "image": {"link": image_url}
        }
        
    return _post(payload)


# ---------------------------------------------------------------------------
# FLOW HANDLERS
# ---------------------------------------------------------------------------

def handle_welcome(to: str, session: dict, db: Session):
    # Step 1: Welcome & Store Selection
    customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
    
    # B2B / Returning User Auto-Recognition
    if customer:
        last_order = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.id.desc()).first()
        if last_order:
            session["store"] = last_order.notes or STORES[0]
            
            # Welcome message for returning user
            whatsapp_service.send_text(to, t("en", "welcome_back", name=customer.name or "Partner", store=session["store"]))
            
            # Reorder Suggestions (after 3+ orders)
            order_count = db.query(models.Order).filter(models.Order.customer_id == customer.id).count()
            if order_count >= 3:
                # Mocking top items logic
                items_summary = "- Fresh Goat Curry Cut — 2 boxes\n- Whole Chicken — 1 box"
                whatsapp_service.send_buttons(
                    to,
                    t("en", "smart_reorder_prompt", top_items=items_summary, total="187.50"),
                    [
                        {"id": "reorder_confirm", "title": "✅ Order These"},
                        {"id": "menu_catalog", "title": t("en", "btn_catalog")}
                    ]
                )
            else:
                # If less than 3 orders, just show catalog
                whatsapp_service.send_buttons(
                    to,
                    "What would you like to do?",
                    [
                        {"id": "menu_catalog", "title": t("en", "btn_catalog")},
                        {"id": "menu_cart", "title": t("en", "btn_view_cart")},
                        {"id": "menu_help", "title": t("en", "btn_help")}
                    ]
                )
            
            session["state"] = "returning_welcome"
            return

    # First time user: Literal Welcome + Store Selection
    whatsapp_service.send_text(to, t("en", "welcome"))
    whatsapp_service.send_buttons(
        to,
        "📍 Select your store location:",
        [
            {"id": "store_0", "title": "Dallas"},
            {"id": "store_1", "title": "Austin"}
        ]
    )
    session["state"] = "store_select"

def handle_store_selected(to: str, session: dict, db: Session, store_index: int):
    store = STORES[store_index]
    session["store"] = store
    handle_catalogue(to, session, db)

def handle_catalogue(to: str, session: dict, db: Session):
    # Step 2: Simplified Catalogue (List Message)
    store = session.get("store", STORES[0])
    
    products = db.query(models.Product).filter(models.Product.status == "active").all()
    if not products:
        whatsapp_service.send_text(to, "Sorry, no products available currently.")
        return

    # Category Emojis / Icons
    EMOJIS = {
        "Goat": "🐐",
        "Mutton": "🐑",
        "Chicken": "🐔",
        "Seafood": "🐟",
        "Beef": "🥩",
        "Frozen": "❄️",
        "General": "📦"
    }

    sections = []
    # Group products by category mapping
    grouped = {}
    for p in products:
        cat = "General"
        name_lower = p.name.lower()
        if "goat" in name_lower: cat = "Goat"
        elif "mutton" in name_lower: cat = "Mutton"
        elif "chicken" in name_lower: cat = "Chicken"
        elif "fish" in name_lower or "shrimp" in name_lower: cat = "Seafood"
        elif "frozen" in name_lower: cat = "Frozen"
        elif "beef" in name_lower: cat = "Beef"
        
        if cat not in grouped: grouped[cat] = []
        grouped[cat].append(p)

    for cat_name, items in grouped.items():
        emoji = EMOJIS.get(cat_name, EMOJIS["General"])
        rows = []
        for p in items[:10]:
            price = float(p.wholesale_price or p.price or 0)
            rows.append({
                "id": f"add_{p.id}",
                "title": f"{emoji} {p.name[:18]}",
                "description": f"1 Box (40 lbs) · ${price:.2f}/lb"
            })
        if rows:
            sections.append({"title": f"{emoji} {cat_name}", "rows": rows})

    whatsapp_service.send_list(
        to,
        header="Meat2Restaurant Store",
        body=t("en", "catalogue_header", store=store),
        button_label="Browse Products",
        sections=sections[:10]
    )
    session["state"] = "catalogue_view"

def handle_add_to_cart_start(to: str, session: dict, db: Session, product_id: str):
    # Step 3: Swiggy-style increment/decrement logic
    # Automatically add 1 box on the first tap from the catalogue
    handle_cart_update(to, session, db, product_id, 1)

def handle_qty_select(to: str, session: dict, db: Session, product_id: str, qty_str: str):
    if qty_str == "custom":
        whatsapp_service.send_text(to, "✏️ Please type the number of boxes you'd like to add:")
        session["pending_item"] = product_id
        session["state"] = "qty_custom"
        return
    
    qty = float(qty_str)
    handle_cart_update(to, session, db, product_id, qty)

def handle_cart_update(to: str, session: dict, db: Session, product_id: str, boxes: float):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product: return

    price = float(product.wholesale_price or product.price or 0)
    weight_per_box = 40
    
    # Check if item already in cart
    item = next((i for i in session["cart"] if i["id"] == str(product_id)), None)
    
    if item:
        item["qty"] += boxes
        if item["qty"] <= 0:
            session["cart"].remove(item)
            whatsapp_service.send_text(to, f"❌ {product.name} removed from cart.")
            return handle_catalogue(to, session, db)
        item["weight"] = item["qty"] * weight_per_box
        item["total"] = item["qty"] * weight_per_box * price
    elif boxes > 0:
        item = {
            "id": str(product_id),
            "name": product.name,
            "qty": boxes,
            "price_per_lb": price,
            "weight": boxes * weight_per_box,
            "total": boxes * weight_per_box * price
        }
        session["cart"].append(item)

    # Simplified Swiggy-style control message
    body = t("en", "qty_control", 
             name=product.name, 
             qty=item["qty"], 
             weight=int(item["weight"]), 
             total=item["total"])
    
    whatsapp_service.send_interactive_buttons(
        to,
        body,
        [
            {"id": f"dec_{product_id}", "title": "➖"},
            {"id": f"inc_{product_id}", "title": "➕"},
            {"id": "menu_cart", "title": "🛒 View Cart"}
        ]
    )
    session["state"] = "qty_control"


def handle_add_to_cart(to: str, session: dict, db: Session, product_id: str, boxes: float):
    # This now just calls handle_cart_update
    handle_cart_update(to, session, db, product_id, boxes)


def handle_view_cart(to: str, session: dict):
    cart = session["cart"]
    store = session.get("store", STORES[0])

    if not cart:
        whatsapp_service.send_interactive_buttons(
            to,
            "🛒 Your cart is empty. Browse products to start ordering!",
            [{"id": "menu_catalog", "title": "🛒 Browse Products"}]
        )
        return

    items_text = ""
    total_weight = 0
    subtotal = 0
    
    for i in cart:
        items_text += f"\n• {i['name']}\n  {i['qty']} boxes · {i['weight']} lbs · ${i['total']:.2f}\n"
        total_weight += i['weight']
        subtotal += i['total']

    tax = subtotal * 0.0825
    total = subtotal + tax
    
    body = t("en", "cart_header", store=store) + items_text + t("en", "cart_footer", 
                                                               count=len(cart), 
                                                               weight=total_weight, 
                                                               subtotal=subtotal, 
                                                               tax=tax, 
                                                               total=total)
    
    session["checkout"]["total"] = total
    session["checkout"]["subtotal"] = subtotal
    session["checkout"]["tax"] = tax
    session["checkout"]["weight"] = total_weight

    whatsapp_service.send_interactive_buttons(
        to,
        body,
        [
            {"id": "cart_checkout", "title": "🚢 Checkout"},
            {"id": "cart_edit", "title": "✏️ Modify Qty"},
            {"id": "cart_clear", "title": "❌ Clear Cart"}
        ]
    )
    session["state"] = "cart_view"

def handle_edit_cart(to: str, session: dict):
    cart = session["cart"]
    if not cart: return handle_view_cart(to, session)

    whatsapp_service.send_text(to, "✏️ *Edit Cart Items:*")
    for i in cart:
        body = f"📦 *{i['name']}*\n{i['qty']} Boxes · {i['weight']} lbs · ${i['total']:.2f}"
        whatsapp_service.send_interactive_buttons(
            to,
            body,
            [
                {"id": f"dec_{i['id']}", "title": "➖"},
                {"id": f"inc_{i['id']}", "title": "➕"},
                {"id": f"rem_{i['id']}", "title": "❌ Remove"}
            ]
        )
    
    whatsapp_service.send_interactive_buttons(
        to,
        "─────────────────────────",
        [{"id": "menu_cart", "title": "🔙 Back to Cart Summary"}]
    )

def handle_checkout_start(to: str, session: dict):
    whatsapp_service.send_text(to, "👤 *Quick Checkout*\n\nPlease enter your *Full Name*:")
    session["state"] = "checkout_name"

def handle_checkout_name(to: str, session: dict, name: str):
    session["checkout"]["name"] = name
    whatsapp_service.send_text(to, f"Thanks {name}! Please enter your *Phone Number* for delivery updates:")
    session["state"] = "checkout_phone"

def handle_checkout_phone(to: str, session: dict, phone: str):
    session["checkout"]["phone"] = phone
    whatsapp_service.send_interactive_buttons(
        to,
        t("en", "select_delivery_type"),
        [
            {"id": "del_pickup", "title": "Pickup"},
            {"id": "del_home", "title": "Delivery"}
        ]
    )
    session["state"] = "awaiting_delivery_type"

def handle_delivery_type_selected(to: str, session: dict, del_type: str):
    session["checkout"]["delivery_type"] = del_type
    store = session.get("store", STORES[0])
    
    if del_type == "delivery":
        whatsapp_service.send_text(to, "📍 Please type your *delivery address*:\n(e.g. 123 Main St, Dallas, TX 75001)")
        session["state"] = "awaiting_delivery_address"
    else:
        # Step 4: Pickup time slot list
        slots = [
            {"id": "time_asap", "title": "🚀 ASAP (~45 min)"},
            {"id": "time_2pm", "title": "Today 2:00 PM"},
            {"id": "time_4pm", "title": "Today 4:00 PM"},
            {"id": "time_6pm", "title": "Today 6:00 PM"},
            {"id": "time_morning", "title": "Tomorrow Morning"},
            {"id": "time_custom", "title": "✏️ Custom Time"},
        ]
        whatsapp_service.send_list(
            to,
            header="⏰ Select Pickup Time",
            body=t("en", "select_pickup_time", store=store),
            button_label="Choose Time",
            sections=[{"title": "Available Slots", "rows": slots}]
        )
        session["state"] = "awaiting_pickup_time"

def handle_payment_selection_start(to: str, session: dict):
    # Step 5: Payment Selection
    import random, string
    order_id = "M2R-" + "".join(random.choices(string.digits, k=6))
    session["last_order_id"] = order_id
    
    whatsapp_service.send_list(
        to,
        header="💳 Payment Method",
        body=t("en", "payment_selection"),
        button_label="Choose Payment",
        sections=[{
            "title": "Payment Options",
            "rows": [
                {"id": "pay_cod", "title": "💵 Cash on Delivery", "description": "Pay when you receive"},
                {"id": "pay_credit", "title": "💳 Credit Card", "description": "Pay securely with Card"},
                {"id": "pay_debit", "title": "💳 Debit Card", "description": "Pay with Debit Card"},
                {"id": "pay_store", "title": "🏪 Pay at Store", "description": "Pay at pickup point"},
                {"id": "pay_next", "title": "📦 Next Delivery", "description": "Bill on next order"}
            ]
        }]
    )
    session["state"] = "await_payment_method"


def handle_generate_payment(to: str, session: dict):
    order_id = session["last_order_id"]
    checkout = session["checkout"]
    
    payment_link = f"https://pay.farm2cook.com/order/{order_id}"
    
    whatsapp_service.send_text(to, t("en", "payment_ready",
        link=payment_link,
        subtotal=checkout["subtotal"],
        tax=checkout["tax"],
        total=checkout["total"]
    ))

    whatsapp_service.send_interactive_buttons(
        to,
        "Ready to confirm?",
        [
            {"id": "paid_confirm", "title": "✅ I've Paid"},
            {"id": "cancel_order", "title": "❌ Cancel Order"}
        ]
    )


def _create_whatsapp_order(to: str, session: dict, db: Session, payment_status: str):
    cart = session.get("cart", [])
    checkout = session.get("checkout", {})
    store = session.get("store", "Main Store")
    
    # 1. Get or Create Customer
    customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
    if not customer:
        customer = models.Customer(
            name=checkout.get("name", "WhatsApp User"),
            phone=to,
            customer_type="retail",
            status="active"
        )
        db.add(customer)
        db.flush()

    # 2. Create Order
    total = checkout.get("total", sum(i["price"]*i["qty"] for i in cart))
    
    # Parse pickup time if it exists
    p_time = checkout.get("pickup_time")
    p_dt = None
    if p_time and p_time != "ASAP":
        try:
            # Simple heuristic for time parsing if not date-qualified
            # In a real app we'd use a better parser
            now = datetime.utcnow()
            p_dt = datetime.strptime(p_time, "%I:%M %p").replace(year=now.year, month=now.month, day=now.day)
        except:
            pass

    new_order = models.Order(
        customer_id=customer.id,
        total_amount=total,
        status="confirmed",
        order_source="whatsapp",
        payment_status=payment_status,
        delivery_type=checkout.get("delivery_type", "pickup"),
        delivery_address=checkout.get("delivery_address"),
        pickup_time=p_dt,
        notes=f"Source: WhatsApp. Contact: {checkout.get('name')}",
    )
    db.add(new_order)
    db.flush()

    # 3. Create Items
    for item in cart:
        try:
            pid = int(item["id"])
            order_item = models.OrderItem(
                order_id=new_order.id,
                product_id=pid,
                quantity=item["qty"],
                unit_price=item["price"],
                total_price=item["price"] * item["qty"]
            )
            db.add(order_item)
            
            # Reduce stock
            product = db.query(models.Product).filter(models.Product.id == pid).first()
            if product:
                product.stock_quantity -= item["qty"]
                db.add(product)
        except ValueError:
            pass # Demo products
            
    db.commit()
    return new_order.id

def handle_order_confirmed(to: str, session: dict, db: Session, method: str = "Card"):
    cart = session["cart"]
    checkout = session["checkout"]
    order_id = session["last_order_id"]
    store = session["store"]
    
    try:
        real_id = _create_whatsapp_order(to, session, db, payment_status="paid" if method == "Card" else "pending")
        session["last_order_id"] = f"M2R-{real_id}"
    except Exception as e:
        logger.error(f"[WA DB ERROR] {e}")

    # 1. Send Confirmation Card
    whatsapp_service.send_text(to, t("en", "order_confirmed_header"))
    
    items_summary = "\n".join([f"• {i['name']} · {i['qty']} boxes · ${i['total']:.2f}" for i in cart])
    whatsapp_service.send_text(to, items_summary)
    
    whatsapp_service.send_text(to, t("en", "order_confirmed_footer",
        total=checkout["total"],
        store=store,
        time=checkout.get("pickup_time", "~45 min"),
        name=checkout.get("name", "Ahmed"),
        order_id=session["last_order_id"]
    ))

    # 2. Generate and Send PDF Invoice
    pdf_path = pdf_generator.generate_invoice({
        "order_id": session["last_order_id"],
        "date": datetime.now().strftime("%Y-%m-%d"),
        "customer_name": checkout.get("name", "Ahmed"),
        "customer_phone": to,
        "store": store,
        "items": [{"name": i["name"], "qty": f"{i['qty']} boxes ({i['weight']} lbs)", "price": f"${i['total']:.2f}"} for i in cart],
        "subtotal": f"${checkout['subtotal']:.2f}",
        "tax": f"${checkout['tax']:.2f}",
        "total": f"${checkout['total']:.2f}",
        "payment_method": method
    })
    
    media_id = whatsapp_service.upload_media(pdf_path)
    if media_id:
        whatsapp_service.send_document(to, media_id, f"Invoice_{session['last_order_id']}.pdf")

    # 3. Schedule 30-min Reminder
    # For demo/test, we calculate current time + time to order minus 30 mins
    # Assuming pickup time is today
    reminder_time = datetime.now() + timedelta(minutes=5) # Demo reminder in 5 mins
    notification_scheduler.schedule_reminder(to, session["last_order_id"], 30, reminder_time, lambda t, oid: whatsapp_service.send_text(t, f"⏰ *Reminder:* Your order *{oid}* is being packed and will be ready in 30 minutes!"))

    # 4. Rating Flow
    whatsapp_service.send_interactive_buttons(
        to,
        "⭐ *How was your ordering experience today?*",
        [
            {"id": "rate_5", "title": "⭐⭐⭐⭐⭐ Excellent"},
            {"id": "rate_4", "title": "⭐⭐⭐⭐ Good"},
            {"id": "rate_123", "title": "💬 Feedback"}
        ]
    )
    session["state"] = "awaiting_rating_stars"

def handle_pay_later(to: str, session: dict, method: str, db: Session):
    handle_order_confirmed(to, session, db, method=method)


def handle_rating_stars(to: str, session: dict, db: Session, btn_id: str):
    stars = 5
    if btn_id == "rate_4": stars = 4
    elif btn_id == "rate_123": stars = 3
    
    session["rating"] = {"stars": stars}
    send_text(to, "📝 Almost done! Any comments or suggestions for us? (Or type 'No' to skip)")
    session["state"] = "awaiting_rating_comment"


def handle_rating_comment(to: str, session: dict, db: Session, comment: str):
    order_id = session.get("last_order_id")
    customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
    
    if order_id and customer:
        # rating = models.Rating(
        #     order_id=order_id,
        #     customer_id=customer.id,
        #     stars=session["rating"]["stars"],
        #     comment=comment if comment.lower() != "no" else None
        # )
        # db.add(rating)
        # db.commit()  # rating removed
        pass

    send_text(to, "🙏 Thank you! Your feedback helps us improve *Meat2Restaurant*.")
    
    lang = session["lang"]
    store = session["store"]
    clear_session(to)
    new_session = get_session(to)
    new_session["lang"] = lang
    new_session["store"] = store
    save_session(to, new_session)


def handle_my_orders(to: str, session: dict, db: Session):
    try:
        customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
        if customer:
            orders = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.id.desc()).limit(5).all()
            if orders:
                lines = ["📦 *Your Recent Orders:*\n"]
                for o in orders:
                    lines.append(f"• Order #{o.id} — {o.status} — ${o.total_amount:.2f}")
                whatsapp_service.send_text(to, "\n".join(lines))
                handle_category_select(to, session, db)
                return
    except Exception as e:
        logger.error(f"[Orders] {e}")
    whatsapp_service.send_text(to, "📦 No recent orders found.\n\nStart shopping to place your first order!")
    handle_category_select(to, session, db)

def handle_delivery_address(to: str, session: dict, address: str):
    session["checkout"]["delivery_address"] = address
    handle_payment_selection_start(to, session)

def handle_pickup_time(to: str, session: dict, time_choice: str):
    if time_choice == "time_asap":
        session["checkout"]["pickup_time"] = "ASAP (~45 min)"
    elif time_choice == "time_2pm":
        session["checkout"]["pickup_time"] = "Today 2:00 PM"
    elif time_choice == "time_4pm":
        session["checkout"]["pickup_time"] = "Today 4:00 PM"
    elif time_choice == "time_6pm":
        session["checkout"]["pickup_time"] = "Today 6:00 PM"
    elif time_choice == "time_morning":
        session["checkout"]["pickup_time"] = "Tomorrow Morning"
    elif time_choice == "time_custom":
        whatsapp_service.send_text(to, "⏰ Please type your desired pickup time (e.g. 5:30 PM):")
        session["state"] = "awaiting_custom_pickup_time"
        return
    else:
        # If it's a list reply, the body is the time string
        session["checkout"]["pickup_time"] = time_choice

    handle_payment_selection_start(to, session)

def process_message(to: str, msg_type: str, body: str, button_id: str, db: Session):
    session = get_session(to)
    state = session["state"]

    print(f"[BOT] {to} | state={state} | body={body!r} | btn={button_id!r}")

    if button_id:
        bid = button_id.lower()

        if bid == "reorder_last":
            customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
            last_order = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.id.desc()).first()
            if last_order:
                session["cart"] = []
                for item in last_order.items:
                    price = float(item.unit_price)
                    weight = float(item.quantity) * 40 # boxes to lbs
                    session["cart"].append({
                        "id": str(item.product_id),
                        "name": item.product.name,
                        "qty": float(item.quantity),
                        "price_per_lb": price,
                        "weight": weight,
                        "total": price * weight
                    })
                handle_view_cart(to, session)
            return

        if bid.startswith("store_"):
            idx = int(bid.replace("store_", ""))
            handle_store_selected(to, session, idx)
            save_session(to, session)
            return

        if bid == "menu_catalog":
            handle_category_select(to, session, db)
            save_session(to, session)
            return

        if bid.startswith("prod_"):
            pid = bid.replace("prod_", "")
            handle_product_card(to, session, db, pid)
            save_session(to, session)
            return

def process_message(to: str, msg_type: str, body: str, button_id: str, db: Session):
    session = get_session(to)
    state = session.get("state", "welcome")

    # Global Commands
    body_upper = body.strip().upper()
    if any(w in body_upper for w in ["HI", "HELLO", "HEY", "START"]):
        clear_session(to)
        handle_welcome(to, get_session(to), db)
        return

    if body_upper == "CART":
        handle_view_cart(to, session)
        save_session(to, session)
        return

    # Interactive Replies
    if button_id:
        bid = button_id
        
        if bid.startswith("store_"):
            handle_store_selected(to, session, db, int(bid.replace("store_", "")))
            save_session(to, session)
            return

        if bid.startswith("cat_page_"):
            handle_catalogue(to, session, db, int(bid.replace("cat_page_", "")))
            save_session(to, session)
            return

        if bid.startswith("add_"):
            handle_add_to_cart_start(to, session, db, bid.replace("add_", ""))
            save_session(to, session)
            return

        if bid.startswith("inc_"):
            handle_cart_update(to, session, db, bid.replace("inc_", ""), 1)
            save_session(to, session)
            return
        if bid.startswith("dec_"):
            handle_cart_update(to, session, db, bid.replace("dec_", ""), -1)
            save_session(to, session)
            return

        if bid == "menu_catalog":
            handle_catalogue(to, session, db)
            save_session(to, session)
            return
        if bid == "menu_cart":
            handle_view_cart(to, session)
            save_session(to, session)
            return
        if bid == "cart_edit":
            handle_edit_cart(to, session)
            save_session(to, session)
            return
        if bid == "cart_checkout":
            handle_checkout_start(to, session)
            save_session(to, session)
            return
        if bid == "cart_clear":
            session["cart"] = []
            whatsapp_service.send_text(to, t("en", "order_cancelled"))
            handle_catalogue(to, session, db)
            save_session(to, session)
            return

        if bid.startswith("del_"):
            handle_delivery_type_selected(to, session, bid.replace("del_", ""))
            save_session(to, session)
            return
        if bid.startswith("time_"):
            # If List reply, use the selection title
            session["checkout"]["pickup_time"] = body
            handle_payment_selection_start(to, session)
            save_session(to, session)
            return
        if bid.startswith("pay_"):
            # Map payment methods to readable strings for DB
            methods = {
                "pay_cod": "Cash on Delivery",
                "pay_credit": "Credit Card",
                "pay_debit": "Debit Card",
                "pay_store": "Pay at Store",
                "pay_next": "Pay on Next Delivery"
            }
            method = methods.get(bid, "Other")
            handle_order_confirmed(to, session, db, method=method)
            save_session(to, session)
            return
        
        if bid == "reorder_last":
            handle_catalogue(to, session, db)
            save_session(to, session)
            return

        if bid == "paid_confirm":
            handle_order_confirmed(to, session, db, method="Card")
            save_session(to, session)
            return

        if bid == "menu_orders":
            handle_my_orders(to, session, db)
            save_session(to, session)
            return

    # Text Input (State-based)
    if state == "qty_custom":
        try:
            qty = float(body.strip())
            handle_cart_update(to, session, db, session["pending_item"], qty)
        except:
            whatsapp_service.send_text(to, "❌ Please enter a valid number of boxes (e.g. 5)")
        save_session(to, session)
        return

    if state == "checkout_name":
        handle_checkout_name(to, session, body.strip())
        save_session(to, session)
        return

    if state == "checkout_phone":
        handle_checkout_phone(to, session, body.strip())
        save_session(to, session)
        return

    if state == "awaiting_delivery_address":
        session["checkout"]["delivery_address"] = body.strip()
        handle_delivery_type_selected(to, session, "delivery")
        save_session(to, session)
        return

    if state == "awaiting_custom_pickup_time":
        session["checkout"]["pickup_time"] = body.strip()
        handle_payment_selection_start(to, session)
        save_session(to, session)
        return

    # Fallback
    if not session.get("store"):
        handle_welcome(to, session, db)
    else:
        handle_catalogue(to, session, db)
    save_session(to, session)


@router.get("/webhook")
def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_VERIFY_TOKEN:
        return PlainTextResponse(content=hub_challenge)
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/order-ready/{order_id}")
async def notify_order_ready(order_id: int, db: Session = Depends(deps.get_db)):
    """Triggered by Admin Panel to notify customer order is ready"""
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order or not order.customer:
        raise HTTPException(status_code=404, detail="Order or Customer not found")
    
    to = order.customer.phone
    lang = "en" # Default or get from customer pref if we added it
    
    msg = f"✅ *Good news!* Your order *#{order_id}* is freshly packed and ready for pickup at *Meat2Restaurant*.\n\n📍 Location: {order.notes or 'Store'}\n📦 Ready for: *{order.customer.name}*\n\n_See you soon!_ 🥩"
    
    send_text(to, msg)
    
    # Send interactive buttons for direction/support
    send_buttons(
        to,
        "Need help finding us?",
        [
            {"id": "get_directions", "title": "📍 Get Directions"},
            {"id": "contact_store", "title": "📞 Call Store"},
        ]
    )
    
    order.reminder_ready_sent = True
    db.add(order)
    db.commit()
    
    return {"status": "success", "message": "Notification sent"}
@router.post("/webhook")
async def whatsapp_webhook(request: Request, db: Session = Depends(deps.get_db)):
    try:
        data = await request.json()

        for entry in data.get("entry", []):
            for change in entry.get("changes", []):
                value = change.get("value", {})

                for message in value.get("messages", []):
                    from_number = message.get("from")
                    msg_type = message.get("type")
                    body = ""
                    button_id = ""

                    if msg_type == "text":
                        body = message.get("text", {}).get("body", "")

                    elif msg_type == "interactive":
                        interactive = message.get("interactive", {})
                        itype = interactive.get("type")
                        if itype == "button_reply":
                            button_id = interactive.get("button_reply", {}).get("id", "")
                            body = interactive.get("button_reply", {}).get("title", "")
                        elif itype == "list_reply":
                            button_id = interactive.get("list_reply", {}).get("id", "")
                            body = interactive.get("list_reply", {}).get("title", "")

                    if from_number and (body or button_id):
                        process_message(from_number, msg_type, body, button_id, db)

        return {"status": "ok"}
    except Exception as e:
        print(f"[WEBHOOK ERROR] {e}")
        import traceback
        traceback.print_exc()
        return {"status": "ok"}
