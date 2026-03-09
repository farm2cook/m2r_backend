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

router = APIRouter()

# ---------------------------------------------------------------------------
# LANGUAGE STRINGS
# ---------------------------------------------------------------------------
STRINGS = {
    "en": {
        "welcome": "🌿 *Assalamu Alaikum!*\n\nWelcome to *Meat2Restaurant* — your trusted Zabiha Halal butcher. 🥩\n\nI'm your order assistant. I'll help you browse fresh meats and place an order.\n\n_Powered by WhatsApp · Secure payments via Stripe_",
        "select_lang": "Please select your preferred language:",
        "lang_set": "Great! Let's get started in *English* 🎉\n\nPlease select your nearest Meat2Restaurant store for pickup:",
        "select_store": "Please select your nearest *Meat2Restaurant* store for pickup:",
        "store_set": "✅ Great! You've selected *{store}*.\n\nNow let's browse our fresh halal meats. Which category would you like to explore?",
        "select_cat": "Which category would you like to explore?",
        "products_header": "Here are our fresh *{cat}* products 🌿 (Showing {start}–{end} of {total}):",
        "qty_prompt": "⚖️ *How many pounds of {name} would you like?*\n\n_Note: Prices are per pound_",
        "add_to_cart": "✅ *{qty} lbs* of *{name}* added to your cart!\nCart total: *${total}*",
        "view_cart_empty": "🛒 Your cart is empty. Browse categories to add items!",
        "view_cart": "🛒 *Your Cart — {count} item(s)*\n\n{items}\n\n*Total: ${total}*",
        "checkout_name": "Almost there! I just need a few quick details.\n\n👤 What is your *full name*?",
        "checkout_phone": "Thanks, *{name}*! 👋\n\n📱 What is your *phone number*? (e.g. 555-000-1234)",
        "select_delivery_type": "🚚 *How would you like to receive your order?*",
        "enter_delivery_address": "📍 Please type your *delivery address*:",
        "select_pickup_time": "⏰ *When would you like to pick up your order?*",
        "preparing_payment": "Perfect! Let me prepare your secure payment link... 🔒",
        "payment_link": "💳 *Secure Payment Link Ready!*\n\nHere's your Stripe payment link:\n🔗 {link}\n\nSubtotal: *${subtotal}*\nTax (8.25%): *${tax}*\n*Grand Total: ${total}*\n\n⏳ This link expires in *15 minutes*.",
        "order_confirmed": "🎉 *Order Confirmed!*\n\n{items}\n\n*Grand Total: ${total}*\n\n📍 Type: *{type}*\n🏠 Address: {address}\n⏰ Time: *{time}*\n👤 Name: {name}\n\n_Order ID: {order_id}_",
        "payment_received": "✅ *Payment received!* Your order *{order_id}* is confirmed.\n🏪 Head to *{store}* — your order will be freshly packed and waiting!\n\n_You'll receive a WhatsApp reminder 30 minutes before your pickup window._",
        "order_cancelled": "❌ Order cancelled. Your cart has been cleared.\n\nType *Hi* anytime to start a new order!",
        "main_menu": "What would you like to do?",
        "btn_catalog": "🛒 Browse Products",
        "btn_view_cart": "🛒 View Cart",
        "btn_checkout": "✅ Checkout",
        "btn_pickup": "🏪 Local Pickup",
        "btn_delivery": "🚚 Home Delivery",
        "btn_asap": "🚀 ASAP (~45 min)",
        "btn_custom_time": "⏳ Custom Time",
        "help_text": "🆘 *Meat2Restaurant Help*\n\nBrowse our fresh Zabiha Halal meats easily.\n\n*Commands:*\n• Send *Hi* to start over\n• Send *Cart* to view your cart\n\n📞 Support: support@meat2restaurant.com",
    },
    "ur": {
        "welcome": "🌿 *السلام علیکم!*\n\n*Meat2Restaurant* میں خوش آمدید — آپ کا قابل اعتماد ذبیحہ حلال قصاب 🥩",
        "select_lang": "براہ کرم اپنی ترجیحی زبان منتخب کریں:",
        "lang_set": "بہت خوب! آئیے *اردو* میں شروع کریں 🎉",
        "select_store": "اپنا قریبی *Meat2Restaurant* اسٹور منتخب کریں:",
        "store_set": "✅ بہت خوب! آپ نے *{store}* منتخب کیا۔",
        "qty_prompt": "⚖️ آپ کو *{name}* کے کتنے پاؤنڈ چاہیے؟",
        "add_to_cart": "✅ *{qty} lbs* *{name}* کارٹ میں شامل!\nکل: *${total}*",
        "select_delivery_type": "🚚 آپ اپنا آرڈر کیسے وصول کرنا چاہیں گے؟",
        "enter_delivery_address": "📍 براہ کرم اپنا *ڈیلیوری ایڈریس* ٹائپ کریں:",
        "select_pickup_time": "⏰ آپ اپنا آرڈر کب اٹھانا چاہیں گے؟",
        "order_confirmed": "🎉 *آرڈر کنفرم!*\n\n📍 قسم: *{type}*\n⏰ وقت: *{time}*\n👤 نام: {name}\n\n_آرڈر ID: {order_id}_",
    },
    "ar": {
        "welcome": "🌿 *السلام عليكم!*\n\nمرحباً بك في *Meat2Restaurant* — جزارك الحلال الموثوق 🥩",
        "select_lang": "الرجاء اختيار لغتك المفضلة:",
        "lang_set": "رائع! لنبدأ بالعربية 🎉",
        "select_store": "اختر أقرب متجر *Meat2Restaurant* للاستلام:",
        "qty_prompt": "⚖️ كم رطلاً من *{name}* تريد؟",
        "add_to_cart": "✅ تم إضافة *{qty} رطل* من *{name}*!\nالمجموع: *${total}*",
        "select_delivery_type": "🚚 كيف ترغب في استلام طلبك؟",
        "enter_delivery_address": "📍 الرجاء كتابة *عنوان التوصيل*:",
        "select_pickup_time": "⏰ متى ترغب في استلام طلبك؟",
        "order_confirmed": "🎉 *تم تأكيد الطلب!*\n\n📍 النوع: *{type}*\n⏰ الوقت: *{time}*\n👤 الاسم: {name}\n\n_رقم الطلب: {order_id}_",
    },
    "hi": {
        "welcome": "🌿 *आदाब!*\n\n*Meat2Restaurant*માં તમારું સ્વાગત છે — તમારો ભરોસાપાત્ર હલાલ કસાઈ 🥩",
        "select_lang": "कृपया अपनी पसंदीदा भाषा चुनें:",
        "lang_set": "बढ़िया! *हिंदी* में शुरू करते हैं 🎉",
        "select_store": "पिकअप के लिए अपना नजदीकी *Meat2Restaurant* स्टोर चुनें:",
        "qty_prompt": "⚖️ आपको *{name}* के कितने पाउंड चाहिए?",
        "add_to_cart": "✅ *{qty} lbs* *{name}* कार्ट में जोड़ा!\nकुल: *${total}*",
        "select_delivery_type": "🚚 आप अपना ऑर्डर कैसे प्राप्त करना चाहेंगे?",
        "enter_delivery_address": "📍 कृपया अपना *डिलीवरी पता* टाइप करें:",
        "select_pickup_time": "⏰ आप अपना ऑर्डर कब उठाना चाहेंगे?",
        "order_confirmed": "🎉 *ऑर्डर कन्फर्म!*\n\n📍 प्रकार: *{type}*\n⏰ समय: *{time}*\n👤 नाम: {name}\n\n_ऑर्डर ID: {order_id}_",
    },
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
            "pending_order_id": None,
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
        "pending_order_id": None,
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

def handle_welcome(to: str, session: dict):
    lang = session["lang"]
    send_text(to, t(lang, "welcome"))
    send_list(
        to,
        header="🌐 Language / زبان / لغة / भाषा",
        body=t(lang, "select_lang"),
        button_label="Select / منتخب",
        sections=[{
            "title": "Choose your language",
            "rows": [
                {"id": "lang_en", "title": "🇺🇸 English"},
                {"id": "lang_ur", "title": "🇵🇰 اردو"},
                {"id": "lang_ar", "title": "🇸🇦 عربي"},
                {"id": "lang_hi", "title": "🇮🇳 हिंदी"},
            ]
        }]
    )
    session["state"] = "lang_select"


def handle_lang_selected(to: str, session: dict, lang_code: str):
    session["lang"] = lang_code
    lang = lang_code
    send_text(to, t(lang, "lang_set"))
    handle_store_select(to, session)


def handle_store_select(to: str, session: dict):
    lang = session["lang"]
    # Safely truncate titles to 24 chars max just in case
    rows = [{"id": f"store_{i}", "title": s[:24]} for i, s in enumerate(STORES)]
    send_list(
        to,
        header="📍 Farm2Cook Stores",
        body=t(lang, "select_store"),
        button_label="Select Store",
        sections=[{"title": "Available Stores", "rows": rows}],
        footer="All stores offer fresh daily Zabiha Halal."
    )
    session["state"] = "store_select"


def handle_store_selected(to: str, session: dict, store_index: int):
    lang = session["lang"]
    store = STORES[store_index]
    session["store"] = store
    send_text(to, t(lang, "store_set", store=store))
    handle_main_menu(to, session)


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


def handle_category_select(to: str, session: dict):
    lang = session["lang"]
    rows = [{"id": f"cat_{i}", "title": cat[:24], "description": f"Browse {cat.split(' ',1)[-1].lower()}"[:72]} for i, cat in enumerate(CATEGORIES)]
    rows.append({"id": "cat_cart", "title": t(lang, "btn_view_cart")[:24]})
    rows.append({"id": "cat_checkout", "title": t(lang, "btn_checkout")[:24]})

    send_list(
        to,
        header="🌿 Fresh Halal Meats",
        body=t(lang, "select_cat"),
        button_label="Browse",
        sections=[{"title": "Categories", "rows": rows}],
        footer="All products are Zabiha Halal certified."
    )
    session["state"] = "cat_select"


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


def handle_add_to_cart(to: str, session: dict, db: Session, product_id: str):
    lang = session["lang"]
    product = None
    try:
        product = db.query(models.Product).filter(models.Product.id == product_id).first()
    except:
        pass

    if not product:
        # Fallback to demo ids (as before)
        # ... (keeping demo logic if needed, but primarily using DB)
        demo_all = {
            "c1": ("Whole Chicken", 12.99), "c2": ("Chicken Breast", 8.99),
            "c3": ("Chicken Thighs", 6.99), "c4": ("Chicken Wings", 5.99),
            "g1": ("Premium Baby Goat — Bone-In", 27.49), "g2": ("Goat Curry Cut — Mixed", 22.99),
            "g3": ("Goat Leg Pieces (Bone-In)", 24.99), "g4": ("Goat Chops", 26.99),
            "l1": ("Lamb Chops", 28.99), "l2": ("Lamb Shoulder", 19.99), "l3": ("Ground Lamb", 15.99),
            "b1": ("Prime T-Bone Steak", 32.99), "b2": ("Prime Ribeye Steak", 34.99),
            "b3": ("Prime Filet Mignon", 45.99), "b4": ("Ground Beef 80/20", 9.99),
            "s1": ("Atlantic Salmon", 14.99), "d1": ("Veal Chops", 22.99),
        }
        if product_id in demo_all:
            class FakeP:
                def __init__(self, pid, name, price):
                    self.id = pid; self.name = name; self.price = price
            product = FakeP(product_id, *demo_all[product_id])

    if not product:
        send_text(to, "❌ Product not found.")
        return

    price = float(getattr(product, 'price', getattr(product, 'wholesale_price', 0)))
    if price <= 0:
        price = float(getattr(product, 'price', 0))

    session["state"] = "awaiting_quantity"
    session["pending_item"] = {
        "id": str(product.id),
        "name": product.name,
        "price": price
    }
    
    send_buttons(
        to,
        t(lang, "qty_prompt", name=product.name),
        [
            {"id": "qty_1", "title": "1 lb"},
            {"id": "qty_2", "title": "2 lbs"},
            {"id": "qty_5", "title": "5 lbs"},
        ]
    )


def handle_quantity_input(to: str, session: dict, qty_str: str):
    lang = session["lang"]
    try:
        # Extract numeric value
        qty = float(qty_str.replace(" lbs", "").replace(" lb", "").strip())
        if qty <= 0: raise ValueError()
    except:
        send_text(to, "❌ Please enter a valid quantity in pounds (e.g. 2.5)")
        return

    item = session["pending_item"]
    session["cart"].append({
        "id": item["id"],
        "name": item["name"],
        "price": item["price"],
        "qty": qty
    })
    
    cart_total = sum(i["price"] * i["qty"] for i in session["cart"])
    send_buttons(
        to,
        t(lang, "add_to_cart", name=item["name"], qty=qty, total=f"{cart_total:.2f}"),
        [
            {"id": "nav_back_cat", "title": "◀ Keep Shopping"},
            {"id": "menu_cart", "title": f"🛒 Cart ({len(session['cart'])})"},
        ]
    )
    session["state"] = "browsing"
    session.pop("pending_item", None)


def handle_view_cart(to: str, session: dict):
    lang = session["lang"]
    cart = session["cart"]

    if not cart:
        send_buttons(
            to,
            t(lang, "view_cart_empty"),
            [{"id": "menu_catalog", "title": t(lang, "btn_catalog")}]
        )
        return

    items_text = "\n".join(f"• {item['name']} ×{item['qty']}  ${item['price']*item['qty']:.2f}" for item in cart)
    cart_total = sum(i["price"] * i["qty"] for i in cart)
    
    send_buttons(
        to, 
        t(lang, "view_cart", count=len(cart), items=items_text, total=f"{cart_total:.2f}"),
        [
            {"id": "cart_checkout", "title": t(lang, "btn_proceed")},
            {"id": "menu_catalog", "title": t(lang, "btn_add_more")},
            {"id": "cart_clear", "title": t(lang, "btn_clear_cart")},
        ]
    )
    session["state"] = "cart_view"


def handle_checkout_start(to: str, session: dict):
    lang = session["lang"]
    send_text(to, t(lang, "checkout_name"))
    session["state"] = "checkout_name"


def handle_checkout_name(to: str, session: dict, name: str):
    lang = session["lang"]
    session["checkout"]["name"] = name
    send_text(to, t(lang, "checkout_phone", name=name))
    session["state"] = "checkout_phone"


def handle_checkout_phone(to: str, session: dict, phone: str):
    lang = session["lang"]
    session["checkout"]["phone"] = phone
    
    send_buttons(
        to,
        t(lang, "select_delivery_type"),
        [
            {"id": "del_pickup", "title": t(lang, "btn_pickup")},
            {"id": "del_home", "title": t(lang, "btn_delivery")},
        ]
    )
    session["state"] = "awaiting_delivery_type"


def handle_delivery_type_selected(to: str, session: dict, del_type: str):
    lang = session["lang"]
    session["checkout"]["delivery_type"] = del_type
    
    if del_type == "delivery":
        send_text(to, t(lang, "enter_delivery_address"))
        session["state"] = "awaiting_delivery_address"
    else:
        send_buttons(
            to,
            t(lang, "select_pickup_time"),
            [
                {"id": "time_asap", "title": t(lang, "btn_asap")},
                {"id": "time_custom", "title": t(lang, "btn_custom_time")},
            ]
        )
        session["state"] = "awaiting_pickup_time"


def handle_delivery_address(to: str, session: dict, address: str):
    lang = session["lang"]
    session["checkout"]["delivery_address"] = address
    # After address, proceed to payment
    handle_payment_selection_start(to, session)


def handle_pickup_time(to: str, session: dict, time_choice: str):
    lang = session["lang"]
    if time_choice == "time_asap":
        session["checkout"]["pickup_time"] = "ASAP"
        handle_payment_selection_start(to, session)
    elif time_choice == "time_custom":
        send_text(to, "⏰ Please type your desired pickup time (e.g. 5:30 PM):")
        session["state"] = "awaiting_custom_pickup_time"
    else:
        # User typed custom time
        session["checkout"]["pickup_time"] = time_choice
        handle_payment_selection_start(to, session)


def handle_payment_selection_start(to: str, session: dict):
    lang = session["lang"]
    # Generate Order ID now
    import random, string
    order_id = "M2R-" + "".join(random.choices(string.digits, k=6))
    session["pending_order_id"] = order_id
    
    send_buttons(
        to,
        "💳 How would you like to pay for your order?",
        [
            {"id": "pay_stripe", "title": "💳 Credit / Debit"},
            {"id": "pay_cod", "title": "💵 Cash on Delivery"},
            {"id": "pay_later", "title": "⏳ Pay at Store"},
        ]
    )
    session["state"] = "await_payment_method"


def handle_generate_payment(to: str, session: dict):
    lang = session["lang"]
    cart = session["cart"]
    order_id = session["pending_order_id"]
    subtotal = sum(i["price"] * i["qty"] for i in cart)
    tax = subtotal * 0.0825
    total = subtotal + tax

    payment_link = f"https://pay.farm2cook.com/order/{order_id}"
    
    send_text(to, t(lang, "payment_link",
        link=payment_link,
        subtotal=f"{subtotal:.2f}",
        tax=f"{tax:.2f}",
        total=f"{total:.2f}"
    ))

    send_buttons(
        to,
        "What would you like to do?",
        [
            {"id": "paid_confirm", "title": t(lang, "btn_paid")},
            {"id": "cancel_order", "title": t(lang, "btn_cancel")},
        ]
    )
    session["checkout"]["total"] = total
    session["checkout"]["subtotal"] = subtotal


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

def handle_order_confirmed(to: str, session: dict, db: Session):
    lang = session["lang"]
    cart = session["cart"]
    checkout = session["checkout"]
    order_id = session["pending_order_id"]
    store = session["store"]
    
    try:
        real_id = _create_whatsapp_order(to, session, db, payment_status="paid")
        session["last_order_id"] = real_id
        order_id = f"#{real_id}"
    except Exception as e:
        print(f"[WA DB ERRROR] {e}")

    items_text = "\n".join(f"• {i['name']} ×{i['qty']}  ${i['price']*i['qty']:.2f}" for i in cart)
    total = checkout.get("total", sum(i["price"]*i["qty"] for i in cart))
    
    del_type = "Local Pickup" if checkout.get("delivery_type") == "pickup" else "Home Delivery"
    address = checkout.get("delivery_address", "N/A") if checkout.get("delivery_type") == "delivery" else store
    time_info = checkout.get("pickup_time", "~45 min")

    # The green card view replica
    send_text(to, t(lang, "order_confirmed",
        items=items_text,
        total=f"{total:.2f}",
        type=del_type,
        address=address,
        time=time_info,
        name=checkout.get("name", ""),
        order_id=order_id
    ))

    send_text(to, t(lang, "payment_received", order_id=order_id, store=store))

    # Rating Start
    send_buttons(
        to,
        "⭐ *How was your ordering experience today?*\n\nPlease tap a rating:",
        [
            {"id": "rate_5", "title": "⭐⭐⭐⭐⭐ Excellent"},
            {"id": "rate_4", "title": "⭐⭐⭐⭐ Good"},
            {"id": "rate_123", "title": "💬 Could be better"},
        ]
    )
    session["state"] = "awaiting_rating_stars"


def handle_pay_later(to: str, session: dict, method: str, db: Session):
    lang = session["lang"]
    order_id = session["pending_order_id"]
    store = session["store"]
    checkout = session["checkout"]
    
    try:
        real_id = _create_whatsapp_order(to, session, db, payment_status="pending")
        session["last_order_id"] = real_id
        order_id = f"#{real_id}"
    except Exception as e:
        print(f"[WA DB ERRROR] {e}")
    
    send_text(to, f"⏳ Order *{order_id}* confirmed via {method}!\n\nPay when you arrive at *{store}*.")
    
    # Rating Start
    send_buttons(
        to,
        "⭐ *How was your ordering experience today?*\n\nPlease tap a rating:",
        [
            {"id": "rate_5", "title": "⭐⭐⭐⭐⭐ Excellent"},
            {"id": "rate_4", "title": "⭐⭐⭐⭐ Good"},
            {"id": "rate_123", "title": "💬 Could be better"},
        ]
    )
    session["state"] = "awaiting_rating_stars"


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
    lang = session["lang"]
    try:
        phone = to.replace("91", "", 1) if to.startswith("91") else to
        customer = db.query(models.Customer).filter(models.Customer.phone == to).first()
        if customer:
            orders = db.query(models.Order).filter(models.Order.customer_id == customer.id).order_by(models.Order.id.desc()).limit(5).all()
            if orders:
                lines = ["📦 *Your Recent Orders:*\n"]
                for o in orders:
                    lines.append(f"• Order #{o.id} — {getattr(o,'status','pending')} — ${getattr(o,'total_amount',getattr(o,'total',0)):.2f}")
                send_text(to, "\n".join(lines))
                handle_main_menu(to, session)
                return
    except Exception as e:
        print(f"[Orders] {e}")
    send_text(to, "📦 No recent orders found.\n\nStart shopping to place your first order!")
    handle_main_menu(to, session)


# ---------------------------------------------------------------------------
# MAIN MESSAGE ROUTER
# ---------------------------------------------------------------------------
def process_message(to: str, msg_type: str, body: str, button_id: str, db: Session):
    session = get_session(to)
    lang = session["lang"]
    state = session["state"]

    print(f"[BOT] {to} | state={state} | type={msg_type} | body={body!r} | btn={button_id!r}")

    if button_id:
        bid = button_id.lower()

        if bid.startswith("lang_"):
            handle_lang_selected(to, session, bid.replace("lang_", ""))
            save_session(to, session)
            return

        if bid.startswith("store_"):
            idx = int(bid.replace("store_", ""))
            handle_store_selected(to, session, idx)
            save_session(to, session)
            return

        if bid.startswith("cat_"):
            cat_ref = bid.replace("cat_", "")
            if cat_ref == "cart":
                handle_view_cart(to, session)
            elif cat_ref == "checkout":
                handle_checkout_start(to, session)
            else:
                idx = int(cat_ref)
                session["browse_cat"] = CATEGORIES[idx]
                handle_products(to, session, db, CATEGORIES[idx], 0)
            save_session(to, session)
            return

        if bid.startswith("add_"):
            product_id = bid.replace("add_", "")
            handle_add_to_cart(to, session, db, product_id)
            save_session(to, session)
            return

        if bid.startswith("next_"):
            parts = bid.split("_", 2)
            category = parts[1] if len(parts) > 1 else session.get("browse_cat", "Beef")
            page = int(parts[2]) if len(parts) > 2 else 0
            handle_products(to, session, db, category, page)
            save_session(to, session)
            return
            
        if bid == "pay_stripe":
            send_text(to, t(lang, "preparing_payment"))
            handle_generate_payment(to, session)
            save_session(to, session)
            return

        if bid == "pay_cod":
            handle_pay_later(to, session, "Cash on Delivery", db)
            save_session(to, session)
            return
            
        if bid == "pay_later":
            handle_pay_later(to, session, "Pay at Store", db)
            save_session(to, session)
            return
            
        if bid == "rate_exp":
            send_text(to, "🙏 Thank you! Your feedback helps us improve Farm2Cook.")
            handle_main_menu(to, session)
            save_session(to, session)
            return
            
        if bid == "contact_store":
            send_text(to, f"📞 Contact your {session.get('store', 'nearest')} store at support@farm2cook.com or call +1 555-0192.")
            save_session(to, session)
            return

        if bid == "nav_back_cat":
            handle_category_select(to, session)
            save_session(to, session)
            return

        if bid in ("menu_catalog",):
            handle_category_select(to, session)
            save_session(to, session)
            return

        if bid in ("menu_cart", "cat_cart"):
            handle_view_cart(to, session)
            save_session(to, session)
            return

        if bid == "menu_help":
            send_text(to, t(lang, "help_text"))
            handle_main_menu(to, session)
            save_session(to, session)
            return

        if bid in ("cart_checkout", "cat_checkout"):
            handle_checkout_start(to, session)
            save_session(to, session)
            return

        if bid == "cart_clear":
            session["cart"] = []
            send_text(to, "🗑️ Cart cleared!")
            handle_main_menu(to, session)
            save_session(to, session)
            return

        if bid == "paid_confirm":
            handle_order_confirmed(to, session, db)
            save_session(to, session)
            return

        if bid == "cancel_order":
            session["cart"] = []
            send_text(to, t(lang, "order_cancelled"))
            clear_session(to)
            save_session(to, session)
            return

        if bid == "menu_orders":
            handle_my_orders(to, session, db)
            save_session(to, session)
            return

    body_upper = body.strip().upper()

    if any(w in body_upper for w in ["HI", "HELLO", "HEY", "START", "MARHABA", "SALAM", "SALAAM"]):
        clear_session(to)
        new_session = get_session(to)
        handle_welcome(to, new_session)
        save_session(to, new_session)
        return

    if "CART" in body_upper:
        handle_view_cart(to, session)
        save_session(to, session)
        return

    if "HELP" in body_upper:
        send_text(to, t(lang, "help_text"))
        handle_main_menu(to, session)
        save_session(to, session)
        return

    if state == "awaiting_quantity":
        handle_quantity_input(to, session, button_id or body)
        save_session(to, session)
        return

    if state == "checkout_name":
        handle_checkout_name(to, session, body.strip())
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

    if state == "awaiting_delivery_type":
        dtype = "delivery" if button_id == "del_home" else "pickup"
        handle_delivery_type_selected(to, session, dtype)
        save_session(to, session)
        return

    if state == "awaiting_delivery_address":
        handle_delivery_address(to, session, body.strip())
        save_session(to, session)
        return

    if state == "awaiting_pickup_time":
        handle_pickup_time(to, session, button_id or body.strip())
        save_session(to, session)
        return

    if state == "awaiting_custom_pickup_time":
        handle_pickup_time(to, session, body.strip())
        save_session(to, session)
        return

    if state == "checkout_phone":
        handle_checkout_phone(to, session, body.strip())
        save_session(to, session)
        return

    if state in ("welcome", "lang_select") or not session.get("store"):
        clear_session(to)
        new_session = get_session(to)
        handle_welcome(to, new_session)
        save_session(to, new_session)
    else:
        handle_main_menu(to, session)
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
