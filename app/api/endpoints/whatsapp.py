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
        "welcome": "🥩 *Welcome to Meat2Restaurant!*\n\nYour trusted Zabiha Halal butcher. Fresh cuts. Fast pickup. Easy ordering.\n\nPlease select your store:",
        "welcome_back": "👋 *Welcome back, {name}!*\n\nYour store: *{store}* ✅\nLast order: {last_order}\n\nWould you like to reorder?",
        "smart_reorder_prompt": "⚡ *Quick Reorder Available!*\n\nYour top items:\n{top_items}\n\n*Total: ${total}*",
        "catalogue_header": "🌿 *Fresh Products — {store} Store*\nTap ➕ to add · Tap 🛒 anytime to checkout\n─────────────────────────",
        "qty_prompt": "➕ *{name} added!*\n\nHow many boxes?\n📦 1 box = 40 lbs = ${box_price:.2f}",
        "qty_control": "✅ *{name}*\n📦 {qty} Box ({weight} lbs) · ${total:.2f}\n\nChange quantity:",
        "cart_header": "🛒 *Your Cart — {store} Store*\n━━━━━━━━━━━━━━━━━━━━",
        "cart_footer": "━━━━━━━━━━━━━━━━━━━━\n📦 Total Items: {count} products\n⚖️ Total Weight: {weight} lbs\n💰 Subtotal: ${subtotal:.2f}\n🧾 Tax (8.25%): ${tax:.2f}\n💵 *Total: ${total:.2f}*",
        "select_delivery_type": "🚗 *How would you like to receive your order?*",
        "select_pickup_time": "⏰ *Select your pickup time:*\n📍 {store} Store\n📞 Ready in ~45 min after confirmation",
        "payment_selection": "💳 *Select payment method:*",
        "payment_ready": "💳 *Secure Payment Ready!*\n\n🔗 [{link} →]\n⏳ Link expires in 15 minutes\n\nSubtotal: ${subtotal:.2f}\nTax: ${tax:.2f}\n*Total: ${total:.2f}*",
        "order_confirmed_header": "🎉 *Order Confirmed!*\n━━━━━━━━━━━━━━━━━━━━",
        "order_confirmed_footer": "━━━━━━━━━━━━━━━━━━━━\n💵 Total Paid: ${total:.2f}\n📍 Pickup: {store}\n⏰ Ready by: {time}\n👤 Name: {name}\n📋 Order ID: {order_id}\n━━━━━━━━━━━━━━━━━━━━\n🗺️ [Get Directions →]",
        "order_cancelled": "❌ Order cancelled. Your cart has been cleared.",
        "help_text": "🆘 *Meat2Restaurant Help*\n\n*Commands:*\n• Send *Hi* to start\n• Send *Cart* to view cart",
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

CATEGORIES = ["🐔 Chicken", "🐐 Goat", "🐑 Lamb", "🥩 Beef", "🐟 Seafood", "🥛 Dairy & Veal"]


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
    # Check for returning user
    customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
    if customer:
        last_order = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.id.desc()).first()
        if last_order:
            session["store"] = last_order.notes or STORES[0] # Fallback
            items_summary = ", ".join([f"{item.quantity}x {item.product.name}" for item in last_order.items[:2]])
            
            whatsapp_service.send_interactive_buttons(
                to,
                t("en", "welcome_back", name=customer.name or "Friend", store=session["store"], last_order=items_summary),
                [
                    {"id": "reorder_last", "title": "🔁 Reorder Same"},
                    {"id": "menu_catalog", "title": "🛒 Browse Products"},
                    {"id": "menu_orders", "title": "📦 My Orders"}
                ]
            )
            session["state"] = "returning_welcome"
            return

    # First time user or no history
    whatsapp_service.send_text(to, t("en", "welcome"))
    handle_store_select(to, session)

def handle_store_select(to: str, session: dict):
    rows = [{"id": f"store_{i}", "title": s[:24]} for i, s in enumerate(STORES)]
    whatsapp_service.send_list_message(
        to,
        header="📍 select store",
        body="Please select your store location:",
        button_label="Choose Store",
        sections=[{"title": "Available Stores", "rows": rows}]
    )
    session["state"] = "store_select"

def handle_store_selected(to: str, session: dict, store_index: int):
    store = STORES[store_index]
    session["store"] = store
    handle_category_select(to, session)


def handle_main_menu(to: str, session: dict):
    lang = session["lang"]
    cart_count = len(session["cart"])
    cart_btn_title = f"🛒 Cart ({cart_count})" if cart_count else t(lang, "btn_view_cart")

    send_buttons(
        to,
        body=t(lang, "main_menu"),
        buttons=[
            {"id": "menu_catalog", "title": t(lang, "btn_catalog")},
            {"id": "menu_cart", "title": cart_btn_title},
            {"id": "menu_help", "title": t(lang, "btn_help")},
        ]
    )
    session["state"] = "main_menu"


def handle_category_select(to: str, session: dict, db: Session):
    store = session.get("store", STORES[0])
    
    # Fetch products grouped by category
    cats_data = {}
    products = db.query(models.Product).filter(models.Product.status == "active").all()
    
    if not products:
        # Demo data if DB is empty
        products = [
            {"id": "1", "name": "Fresh Goat Curry Cut", "category": "Goat", "price": 8.99},
            {"id": "2", "name": "Fresh Mutton Curry Cut", "category": "Mutton", "price": 8.49},
            {"id": "3", "name": "Fresh Whole Chicken", "category": "Chicken", "price": 3.99},
        ]

    for p in products:
        c = getattr(p, 'category', 'General')
        if c not in cats_data: cats_data[c] = []
        cats_data[c].append(p)

    sections = []
    for c, items in cats_data.items():
        rows = []
        for i in items[:10]: # Max 10 per section limit
            price = float(getattr(i, 'wholesale_price', getattr(i, 'price', 0)))
            rows.append({
                "id": f"prod_{i.id}",
                "title": i.name[:24],
                "description": f"${price:.2f}/lb • 1 box = 40 lbs"
            })
        sections.append({"title": c[:24], "rows": rows})

    whatsapp_service.send_list_message(
        to,
        header=f"🌿 {store} Catalogue",
        body=t("en", "catalogue_header", store=store),
        button_label="Browse Meats",
        sections=sections[:10] # Max 10 sections limit
    )
    session["state"] = "catalogue_view"

def handle_product_card(to: str, session: dict, db: Session, product_id: str):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product: return
    
    price = float(product.wholesale_price or product.price or 0)
    box_price = price * 40 # 1 box = 40 lbs
    
    body = f"🐐 *{product.name}*\n━━━━━━━━━━━━━━━━━━━━\n📦 1 Box = 40 lbs\n💰 ${price:.2f}/lb · Box Price: ${box_price:.2f}\n🏷️ Zabiha Halal Certified\n✅ In Stock"
    
    whatsapp_service.send_interactive_buttons(
        to,
        body,
        [
            {"id": f"add_{product_id}_1", "title": "➕ Add 1 Box"},
            {"id": f"prod_details_{product_id}", "title": "📋 Details"},
            {"id": "menu_catalog", "title": "🛒 Back to List"}
        ]
    )
    session["state"] = "product_card_view"


def handle_products(to: str, session: dict, db: Session, category: str, page: int = 0):
    lang = session["lang"]
    PAGE_SIZE = 3
    products = []
    
    try:
        cat_keyword = category.split(" ", 1)[-1] if " " in category else category
        all_products = db.query(models.Product).filter(
            models.Product.name.ilike(f"%{cat_keyword}%") |
            (models.Product.category.ilike(f"%{cat_keyword}%") if hasattr(models.Product, 'category') else False)
        ).all()
        products = all_products
    except Exception as e:
        print(f"[DB] Product query error: {e}")

    if not products:
        demo = {
            "Chicken": [
                {"id": "c1", "name": "Whole Chicken", "desc": "2.5–3.5 lbs · Bone-In", "price": 12.99},
                {"id": "c2", "name": "Chicken Breast", "desc": "Boneless · 1 lb pack", "price": 8.99},
                {"id": "c3", "name": "Chicken Thighs", "desc": "Bone-In · 1 lb pack", "price": 6.99},
                {"id": "c4", "name": "Chicken Wings", "desc": "1 lb pack", "price": 5.99},
            ],
            "Goat": [
                {"id": "g1", "name": "Premium Baby Goat — Bone-In", "desc": "2.0–2.2 lbs · Halal", "price": 27.49},
                {"id": "g2", "name": "Goat Curry Cut — Mixed", "desc": "1 lb pack", "price": 22.99},
                {"id": "g3", "name": "Goat Leg Pieces (Bone-In)", "desc": "1 lb pack", "price": 24.99},
                {"id": "g4", "name": "Goat Chops", "desc": "1 lb pack", "price": 26.99},
            ],
            "Lamb": [
                {"id": "l1", "name": "Lamb Chops", "desc": "1 lb pack · Bone-In", "price": 28.99},
                {"id": "l2", "name": "Lamb Shoulder", "desc": "Bone-In · per lb", "price": 19.99},
                {"id": "l3", "name": "Ground Lamb", "desc": "1 lb pack", "price": 15.99},
            ],
            "Beef": [
                {"id": "b1", "name": "Prime T-Bone Steak", "desc": "Per lb", "price": 32.99},
                {"id": "b2", "name": "Prime Ribeye Steak", "desc": "Per lb", "price": 34.99},
                {"id": "b3", "name": "Prime Filet Mignon", "desc": "Per lb", "price": 45.99},
                {"id": "b4", "name": "Ground Beef 80/20", "desc": "1 lb pack", "price": 9.99},
            ],
            "Seafood": [
                {"id": "s1", "name": "Atlantic Salmon", "desc": "Per lb · Fresh", "price": 14.99},
            ],
            "Dairy & Veal": [
                {"id": "d1", "name": "Veal Chops", "desc": "Per lb · Bone-In", "price": 22.99},
            ],
        }
        cat_key = category.split(" ", 1)[-1] if " " in category else category
        raw = demo.get(cat_key, demo.get("Beef", []))
        class PObj:
            def __init__(self, d):
                self.id = d["id"]; self.name = d["name"]; self.desc = d.get("desc", ""); self.price = d["price"]; self.image_url = None
        products = [PObj(p) for p in raw]

    total = len(products)
    start = page * PAGE_SIZE
    end = min(start + PAGE_SIZE, total)
    page_products = products[start:end]

    cat_emoji = category.split(" ")[0] if " " in category else "🥩"
    cat_name = category.split(" ", 1)[-1] if " " in category else category

    send_text(to, t(lang, "products_header", cat=cat_name, start=start+1, end=end, total=total))

    for p in page_products:
        desc = getattr(p, 'desc', getattr(p, 'description', ''))
        price = float(getattr(p, 'price', getattr(p, 'wholesale_price', 0)))
        if price <= 0:
            price = float(getattr(p, 'price', 0)) # fallback
            
        img_url = getattr(p, 'image_url', None)
        send_product_card(to, p.name, desc, price, str(p.id), cat_emoji, img_url)

    nav_buttons = []
    if end < total:
        nav_buttons.append({"id": f"next_{category}_{page+1}", "title": t(lang, "btn_next")})
    nav_buttons.append({"id": "nav_back_cat", "title": t(lang, "btn_back_cat")})
    if session["cart"]:
        nav_buttons.append({"id": "menu_cart", "title": f"🛒 Cart ({len(session['cart'])})"})

    if nav_buttons:
        send_buttons(to, "─────────────", nav_buttons[:3])

    session["state"] = "browsing"
    session["browse_cat"] = category
    session["browse_page"] = page


def handle_add_to_cart(to: str, session: dict, db: Session, product_id: str, boxes: float):
    product = db.query(models.Product).filter(models.Product.id == product_id).first()
    if not product: return

    price = float(product.wholesale_price or product.price or 0)
    weight = boxes * 40
    total = price * weight

    # Check if item already in cart
    found = False
    for item in session["cart"]:
        if item["id"] == str(product_id):
            item["qty"] += boxes
            item["weight"] += weight
            item["total"] += total
            found = True
            break
    
    if not found:
        session["cart"].append({
            "id": str(product_id),
            "name": product.name,
            "qty": boxes,
            "price_per_lb": price,
            "weight": weight,
            "total": total
        })

    # Send quantity control message
    cart_item = next(i for i in session["cart"] if i["id"] == str(product_id))
    body = t("en", "qty_control", 
             name=product.name, 
             qty=cart_item["qty"], 
             weight=cart_item["weight"], 
             total=cart_item["total"])
    
    whatsapp_service.send_interactive_buttons(
        to,
        body,
        [
            {"id": f"dec_{product_id}", "title": "➖ Remove Box"},
            {"id": f"inc_{product_id}", "title": "➕ Add Box"},
            {"id": "menu_cart", "title": f"🛒 View Cart ({len(session['cart'])})"}
        ]
    )
    session["state"] = "qty_control"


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
    
    # We'll send individual cards for editing if they click 'Edit Cart', 
    # but for view cart we show summary.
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
            {"id": "cart_checkout", "title": "✅ Checkout"},
            {"id": "menu_catalog", "title": "➕ Add More"},
            {"id": "cart_clear", "title": "🗑️ Clear Cart"}
        ]
    )
    session["state"] = "cart_view"


def handle_checkout_start(to: str, session: dict):
    whatsapp_service.send_text(to, "👤 *Quick Checkout*\n\nPlease enter your *Full Name*:")
    session["state"] = "checkout_name"


def handle_checkout_name(to: str, session: dict, name: str):
    session["checkout"]["name"] = name
    whatsapp_service.send_text(to, f"Thanks *{name}*! Please enter your *Phone Number* for delivery updates:")
    session["state"] = "checkout_phone"


def handle_checkout_phone(to: str, session: dict, phone: str):
    session["checkout"]["phone"] = phone
    whatsapp_service.send_interactive_buttons(
        to,
        "How would you like to receive your order?",
        [
            {"id": "del_pickup", "title": "🏪 Local Pickup"},
            {"id": "del_home", "title": "🚚 Home Delivery"}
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
        # Pickup time slots
        slots = [
            {"id": "time_asap", "title": "🚀 ASAP (~45 min)"},
            {"id": "time_2pm", "title": "Today 2:00 PM"},
            {"id": "time_4pm", "title": "Today 4:00 PM"},
            {"id": "time_6pm", "title": "Today 6:00 PM"},
            {"id": "time_morning", "title": "Tomorrow Morning"},
            {"id": "time_custom", "title": "✏️ Custom Time"},
        ]
        whatsapp_service.send_list_message(
            to,
            header="⏰ Pickup Time",
            body=t("en", "select_pickup_time", store=store),
            button_label="Select Time",
            sections=[{"title": "Available Slots", "rows": slots}]
        )
        session["state"] = "awaiting_pickup_time"

def handle_payment_selection_start(to: str, session: dict):
    # Generate Order ID
    import random, string
    order_id = "M2R-" + "".join(random.choices(string.digits, k=6))
    session["last_order_id"] = order_id
    
    whatsapp_service.send_list_message(
        to,
        header="💳 Payment",
        body=t("en", "payment_selection"),
        button_label="Choose Payment",
        sections=[{
            "title": "Payment Options",
            "rows": [
                {"id": "pay_cod", "title": "💵 Cash on Delivery", "description": "Pay when you receive"},
                {"id": "pay_stripe", "title": "💳 Credit / Debit Card", "description": "Pay securely now"},
                {"id": "pay_store", "title": "🏪 Pay at Store", "description": "Pay at pickup"},
                {"id": "pay_next", "title": "📦 Pay on Next Delivery", "description": "For B2B partners"}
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
        rating = models.Rating(
            order_id=order_id,
            customer_id=customer.id,
            stars=session["rating"]["stars"],
            comment=comment if comment.lower() != "no" else None
        )
        db.add(rating)
        db.commit()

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

        if bid.startswith("add_"):
            parts = bid.split("_")
            pid = parts[1]
            boxes = float(parts[2])
            handle_add_to_cart(to, session, db, pid, boxes)
            save_session(to, session)
            return

        if bid.startswith("inc_"):
            pid = bid.replace("inc_", "")
            handle_add_to_cart(to, session, db, pid, 1)
            save_session(to, session)
            return

        if bid.startswith("dec_"):
            pid = bid.replace("dec_", "")
            for i, item in enumerate(session["cart"]):
                if item["id"] == pid:
                    item["qty"] -= 1
                    if item["qty"] <= 0:
                        session["cart"].pop(i)
                        handle_category_select(to, session, db)
                    else:
                        item["weight"] -= 40
                        item["total"] -= item["price_per_lb"] * 40
                        handle_add_to_cart(to, session, db, pid, 0)
                    break
            save_session(to, session)
            return

        if bid == "menu_cart":
            handle_view_cart(to, session)
            save_session(to, session)
            return

        if bid == "cart_checkout":
            handle_checkout_start(to, session)
            save_session(to, session)
            return

        if bid == "cart_clear":
            session["cart"] = []
            whatsapp_service.send_text(to, t("en", "order_cancelled"))
            handle_welcome(to, session, db)
            save_session(to, session)
            return

        if bid.startswith("del_"):
            dtype = "delivery" if bid == "del_home" else "pickup"
            handle_delivery_type_selected(to, session, dtype)
            save_session(to, session)
            return

        if bid.startswith("time_"):
            handle_pickup_time(to, session, bid)
            save_session(to, session)
            return

        if bid == "pay_stripe":
            handle_generate_payment(to, session)
            save_session(to, session)
            return

        if bid == "pay_cod":
            handle_pay_later(to, session, "Cash on Delivery", db)
            save_session(to, session)
            return

        if bid == "pay_store":
            handle_pay_later(to, session, "Pay at Store", db)
            save_session(to, session)
            return

        if bid == "pay_next":
            handle_pay_later(to, session, "Pay on Next Delivery", db)
            save_session(to, session)
            return

        if bid == "paid_confirm":
            handle_order_confirmed(to, session, db)
            save_session(to, session)
            return

        if bid == "cancel_order":
            session["cart"] = []
            whatsapp_service.send_text(to, t("en", "order_cancelled"))
            clear_session(to)
            save_session(to, session)
            return

        if bid == "menu_orders":
            handle_my_orders(to, session, db)
            save_session(to, session)
            return

        if bid == "paid_confirm":
            handle_order_confirmed(to, session, db)
            save_session(to, session)
            return

        if bid == "cancel_order":
            session["cart"] = []
            whatsapp_service.send_text(to, t("en", "order_cancelled"))
            clear_session(to)
            save_session(to, session)
            return

        if bid == "menu_orders":
            handle_my_orders(to, session, db)
            save_session(to, session)
            return

    body_upper = body.strip().upper()

    if any(w in body_upper for w in ["HI", "HELLO", "HEY", "START"]):
        clear_session(to)
        new_session = get_session(to)
        handle_welcome(to, new_session, db)
        save_session(to, new_session)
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
        handle_delivery_address(to, session, body.strip())
        save_session(to, session)
        return

    if state == "awaiting_custom_pickup_time":
        handle_pickup_time(to, session, body.strip())
        save_session(to, session)
        return

    if state == "awaiting_rating_stars":
        handle_rating_stars(to, session, db, button_id)
        save_session(to, session)
        return

    if state == "awaiting_rating_comment":
        handle_rating_comment(to, session, db, body.strip())
        save_session(to, session)
        return

    # Fallback
    if not session.get("store"):
        handle_welcome(to, session, db)
    else:
        handle_category_select(to, session, db)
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
