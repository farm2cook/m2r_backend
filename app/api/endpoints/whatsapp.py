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
        "welcome": "🌿 *Assalamu Alaikum!*\n\nWelcome to *Farm2Cook* — your trusted Zabiha Halal butcher. 🥩\n\nI'm your order assistant. I'll help you browse fresh meats and place an order for pickup.\n\n_Powered by WhatsApp · Secure payments via Stripe_",
        "select_lang": "Please select your preferred language:",
        "lang_set": "Great! Let's get started in *English* 🎉\n\nPlease select your nearest Farm2Cook store for pickup:",
        "select_store": "Please select your nearest *Farm2Cook* store for pickup:",
        "store_set": "✅ Great! You've selected *{store}*.\n\nNow let's browse our fresh halal meats. Which category would you like to explore?",
        "select_cat": "Which category would you like to explore?",
        "products_header": "Here are our fresh *{cat}* products 🌿 (Showing {start}–{end} of {total}):",
        "add_to_cart": "✅ 🐄 *{name}* added to your cart!\nCart total: *${total}*",
        "view_cart_empty": "🛒 Your cart is empty. Browse categories to add items!",
        "view_cart": "🛒 *Your Cart — {count} item(s)*\n\n{items}\n\n*Total: ${total}*",
        "checkout_name": "Almost there! I just need a few quick details.\n\n👤 What is your *full name*?",
        "checkout_phone": "Thanks, *{name}*! 👋\n\n📱 What is your *phone number*? (e.g. 555-000-1234)",
        "preparing_payment": "Perfect! Let me prepare your secure payment link... 🔒",
        "payment_link": "💳 *Secure Payment Link Ready!*\n\nHere's your Stripe payment link:\n🔗 {link}\n\nSubtotal: *${subtotal}*\nTax (8.25%): *${tax}*\n*Grand Total: ${total}*\n\n⏳ This link expires in *15 minutes*. Your order is reserved during this time.",
        "order_confirmed": "🎉 *Order Confirmed!*\n\n{items}\n\n*Grand Total: ${total}*\n\n📍 Pickup: *{store}*\n⏰ Ready by: *~{ready}*\n👤 Name: {name}\n📱 Phone: {phone}\n\n_Order ID: {order_id}_",
        "payment_received": "✅ *Payment received!* Your order *{order_id}* is confirmed.\n\n🧾 A confirmation has been sent to your number.\n🏪 Head to *{store}* — your order will be freshly packed and waiting!\n\n_You'll receive a WhatsApp reminder 30 minutes before your pickup window._",
        "order_cancelled": "❌ Order cancelled. Your cart has been cleared.\n\nType *Hi* anytime to start a new order!",
        "main_menu": "What would you like to do?",
        "back_menu": "Back to main menu",
        "btn_catalog": "🛒 Browse Products",
        "btn_orders": "📦 My Orders",
        "btn_help": "❓ Help",
        "btn_checkout": "✅ Checkout",
        "btn_view_cart": "🛒 View Cart",
        "btn_add_more": "+ Add More Items",
        "btn_clear_cart": "🗑️ Clear Cart",
        "btn_proceed": "✅ Proceed to Checkout",
        "btn_paid": "✅ I've Paid",
        "btn_pay_later": "⏳ Pay Later",
        "btn_cancel": "❌ Cancel Order",
        "btn_next": "▶ Next Page",
        "btn_back_cat": "◀ Back to Categories",
        "help_text": "🆘 *Farm2Cook Help*\n\nBrowse our fresh Zabiha Halal meats and place pickup orders easily.\n\n*Commands:*\n• Send *Hi* to start over\n• Send *Cart* to view your cart\n• Send *Help* anytime\n\n📞 Support: support@farm2cook.com",
        "pay_later_msg": "⏳ No problem! Your order *{order_id}* is saved.\n\nPay when you arrive at *{store}*. Show this message at the counter.\n\n_Your order will be held for 2 hours._",
    },
    "ur": {
        "welcome": "🌿 *السلام علیکم!*\n\n*Farm2Cook* میں خوش آمدید — آپ کا قابل اعتماد ذبیحہ حلال قصاب 🥩\n\nمیں آپ کا آرڈر اسسٹنٹ ہوں۔",
        "select_lang": "براہ کرم اپنی ترجیحی زبان منتخب کریں:",
        "lang_set": "بہت خوب! آئیے *اردو* میں شروع کریں 🎉",
        "select_store": "اپنا قریبی *Farm2Cook* اسٹور منتخب کریں:",
        "store_set": "✅ بہت خوب! آپ نے *{store}* منتخب کیا۔",
        "select_cat": "کون سی کیٹیگری دیکھنا چاہتے ہیں؟",
        "products_header": "تازہ *{cat}* مصنوعات 🌿 ({start}–{end} از {total}):",
        "add_to_cart": "✅ *{name}* کارٹ میں شامل!\nکل: *${total}*",
        "view_cart_empty": "🛒 آپ کی کارٹ خالی ہے۔",
        "view_cart": "🛒 *آپ کی کارٹ — {count} آئٹم*\n\n{items}\n\n*کل: ${total}*",
        "checkout_name": "آپ کا *پورا نام* کیا ہے؟",
        "checkout_phone": "شکریہ، *{name}*! 📱 آپ کا فون نمبر؟",
        "preparing_payment": "ادائیگی لنک تیار ہو رہا ہے... 🔒",
        "payment_link": "💳 *ادائیگی لنک تیار!*\n\n🔗 {link}\n\n*کل: ${total}*",
        "order_confirmed": "🎉 *آرڈر کنفرم!*\n\n{items}\n\n*کل: ${total}*\n📍 {store}\n⏰ تیار: ~{ready}\n\n_آرڈر ID: {order_id}_",
        "payment_received": "✅ ادائیگی موصول! آرڈر *{order_id}* کنفرم۔\n🏪 *{store}* جائیں۔",
        "order_cancelled": "❌ آرڈر منسوخ۔\n\n*Hi* لکھیں نیا آرڈر شروع کریں۔",
        "main_menu": "آپ کیا کرنا چاہتے ہیں؟",
        "back_menu": "مین مینو",
        "btn_catalog": "🛒 مصنوعات",
        "btn_orders": "📦 میرے آرڈر",
        "btn_help": "❓ مدد",
        "btn_checkout": "✅ چیک آؤٹ",
        "btn_view_cart": "🛒 کارٹ دیکھیں",
        "btn_add_more": "+ مزید شامل کریں",
        "btn_clear_cart": "🗑️ کارٹ صاف",
        "btn_proceed": "✅ چیک آؤٹ",
        "btn_paid": "✅ ادائیگی ہو گئی",
        "btn_pay_later": "⏳ بعد میں",
        "btn_cancel": "❌ منسوخ",
        "btn_next": "▶ اگلا",
        "btn_back_cat": "◀ واپس",
        "help_text": "🆘 *Farm2Cook مدد*\n\n*Hi* لکھیں دوبارہ شروع کریں۔",
        "pay_later_msg": "⏳ آرڈر *{order_id}* محفوظ۔\n*{store}* پر ادائیگی کریں۔",
    },
    "ar": {
        "welcome": "🌿 *السلام عليكم!*\n\nمرحباً بك في *Farm2Cook* — جزارك الحلال الموثوق 🥩",
        "select_lang": "الرجاء اختيار لغتك المفضلة:",
        "lang_set": "رائع! لنبدأ بالعربية 🎉",
        "select_store": "اختر أقرب متجر *Farm2Cook* للاستلام:",
        "store_set": "✅ رائع! اخترت *{store}*.",
        "select_cat": "أي فئة تريد استعراضها؟",
        "products_header": "منتجات *{cat}* الطازجة 🌿 ({start}–{end} من {total}):",
        "add_to_cart": "✅ *{name}* أضيف للسلة!\nالمجموع: *${total}*",
        "view_cart_empty": "🛒 سلتك فارغة.",
        "view_cart": "🛒 *سلتك — {count} عناصر*\n\n{items}\n\n*المجموع: ${total}*",
        "checkout_name": "ما هو *اسمك الكامل*؟",
        "checkout_phone": "شكراً، *{name}*! 📱 رقم هاتفك؟",
        "preparing_payment": "جاري إعداد رابط الدفع... 🔒",
        "payment_link": "💳 *رابط الدفع جاهز!*\n\n🔗 {link}\n\n*المجموع: ${total}*",
        "order_confirmed": "🎉 *تم تأكيد الطلب!*\n\n{items}\n\n*المجموع: ${total}*\n📍 {store}\n⏰ جاهز: ~{ready}\n\n_رقم الطلب: {order_id}_",
        "payment_received": "✅ تم استلام الدفع! الطلب *{order_id}* مؤكد.\n🏪 توجه إلى *{store}*.",
        "order_cancelled": "❌ تم إلغاء الطلب.\n\nاكتب *Hi* لبدء طلب جديد.",
        "main_menu": "ماذا تريد أن تفعل؟",
        "back_menu": "القائمة الرئيسية",
        "btn_catalog": "🛒 تصفح المنتجات",
        "btn_orders": "📦 طلباتي",
        "btn_help": "❓ مساعدة",
        "btn_checkout": "✅ الدفع",
        "btn_view_cart": "🛒 عرض السلة",
        "btn_add_more": "+ إضافة المزيد",
        "btn_clear_cart": "🗑️ تفريغ السلة",
        "btn_proceed": "✅ متابعة الدفع",
        "btn_paid": "✅ دفعت",
        "btn_pay_later": "⏳ الدفع لاحقاً",
        "btn_cancel": "❌ إلغاء",
        "btn_next": "▶ التالي",
        "btn_back_cat": "◀ رجوع",
        "help_text": "🆘 *مساعدة Farm2Cook*\n\nاكتب *Hi* للبدء من جديد.",
        "pay_later_msg": "⏳ تم حفظ طلبك *{order_id}*.\nادفع عند وصولك إلى *{store}*.",
    },
    "hi": {
        "welcome": "🌿 *आदाब!*\n\n*Farm2Cook* में आपका स्वागत है — आपका भरोसेमंद हलाल कसाई 🥩",
        "select_lang": "कृपया अपनी पसंदीदा भाषा चुनें:",
        "lang_set": "बढ़िया! *हिंदी* में शुरू करते हैं 🎉",
        "select_store": "पिकअप के लिए अपना नजदीकी *Farm2Cook* स्टोर चुनें:",
        "store_set": "✅ बढ़िया! आपने *{store}* चुना।",
        "select_cat": "कौन सी श्रेणी देखना चाहते हैं?",
        "products_header": "ताजा *{cat}* उत्पाद 🌿 ({start}–{end} में से {total}):",
        "add_to_cart": "✅ *{name}* कार्ट में जोड़ा!\nकुल: *${total}*",
        "view_cart_empty": "🛒 आपकी कार्ट खाली है।",
        "view_cart": "🛒 *आपकी कार्ट — {count} आइटम*\n\n{items}\n\n*कुल: ${total}*",
        "checkout_name": "आपका *पूरा नाम* क्या है?",
        "checkout_phone": "धन्यवाद, *{name}*! 📱 आपका फोन नंबर?",
        "preparing_payment": "भुगतान लिंक तैयार हो रहा है... 🔒",
        "payment_link": "💳 *भुगतान लिंक तैयार!*\n\n🔗 {link}\n\n*कुल: ${total}*",
        "order_confirmed": "🎉 *ऑर्डर कन्फर्म!*\n\n{items}\n\n*कुल: ${total}*\n📍 {store}\n⏰ तैयार: ~{ready}\n\n_ऑर्डर ID: {order_id}_",
        "payment_received": "✅ भुगतान मिला! ऑर्डर *{order_id}* कन्फर्म।\n🏪 *{store}* जाएं।",
        "order_cancelled": "❌ ऑर्डर रद्द।\n\n*Hi* लिखें नया ऑर्डर शुरू करें।",
        "main_menu": "आप क्या करना चाहते हैं?",
        "back_menu": "मुख्य मेनू",
        "btn_catalog": "🛒 उत्पाद देखें",
        "btn_orders": "📦 मेरे ऑर्डर",
        "btn_help": "❓ सहायता",
        "btn_checkout": "✅ चेकआउट",
        "btn_view_cart": "🛒 कार्ट देखें",
        "btn_add_more": "+ और जोड़ें",
        "btn_clear_cart": "🗑️ कार्ट साफ़",
        "btn_proceed": "✅ चेकआउट करें",
        "btn_paid": "✅ भुगतान हो गया",
        "btn_pay_later": "⏳ बाद में भुगतान",
        "btn_cancel": "❌ रद्द करें",
        "btn_next": "▶ अगला",
        "btn_back_cat": "◀ वापस",
        "help_text": "🆘 *Farm2Cook सहायता*\n\n*Hi* लिखें फिर से शुरू करने के लिए।",
        "pay_later_msg": "⏳ ऑर्डर *{order_id}* सेव किया।\n*{store}* पर भुगतान करें।",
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
    "Frisco — Eldorado, TX",
    "Frisco — Preston, TX",
    "Carrollton, TX",
    "Irving, TX",
    "Plano, TX",
    "McKinney, TX",
    "Little Elm, TX",
    "Niles, IL",
    "Naperville, IL",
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
        # Fallback to demo ids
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

    session["cart"].append({
        "id": str(product.id),
        "name": product.name,
        "price": price,
        "qty": 1,
    })

    cart_total = sum(i["price"] * i["qty"] for i in session["cart"])
    send_buttons(
        to,
        t(lang, "add_to_cart", name=product.name, total=f"{cart_total:.2f}"),
        [
            {"id": "nav_back_cat", "title": "◀ Keep Shopping"},
            {"id": "menu_cart", "title": f"🛒 Cart ({len(session['cart'])})"},
        ]
    )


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
    
    # Generate Order ID now before payment selection
    import random, string
    order_id = "F2C-" + "".join(random.choices(string.digits, k=6))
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
    new_order = models.Order(
        customer_id=customer.id,
        total_amount=total,
        status="confirmed",
        order_source="whatsapp",
        payment_status=payment_status,
        notes=f"Pickup at {store}. WhatsApp Order. Contact: {checkout.get('name')}",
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
        order_id = f"#{real_id} ({order_id})"
    except Exception as e:
        print(f"[WA DB ERRROR] {e}")

    items_text = "\n".join(f"• {i['name']} ×{i['qty']}  ${i['price']*i['qty']:.2f}" for i in cart)
    total = checkout.get("total", sum(i["price"]*i["qty"] for i in cart))
    ready_time = (datetime.now() + timedelta(minutes=45)).strftime("%I:%M %p")

    # The green card view replica
    send_text(to, t(lang, "order_confirmed",
        items=items_text,
        total=f"{total:.2f}",
        store=store,
        ready=ready_time,
        name=checkout.get("name", ""),
        phone=checkout.get("phone", ""),
        order_id=order_id
    ))

    send_text(to, t(lang, "payment_received", order_id=order_id, store=store))

    # Final "Rate Experience" options
    send_buttons(
        to,
        "Thank you for choosing Farm2Cook — *Farm Fresh, Always Halal!* 🌿\n\nPlease let us know how we did:",
        [
            {"id": "menu_catalog", "title": "🛒 Another Order"},
            {"id": "rate_exp", "title": "⭐ Rate Us"},
            {"id": "contact_store", "title": "📞 Contact Store"},
        ]
    )

    clear_session(to)
    new_session = get_session(to)
    new_session["lang"] = lang
    new_session["store"] = store
    save_session(to, new_session)


def handle_pay_later(to: str, session: dict, method: str, db: Session):
    lang = session["lang"]
    order_id = session["pending_order_id"]
    store = session["store"]
    
    try:
        real_id = _create_whatsapp_order(to, session, db, payment_status="pending")
        order_id = f"#{real_id} ({order_id})"
    except Exception as e:
        print(f"[WA DB ERRROR] {e}")
    
    send_text(to, f"⏳ Order *{order_id}* confirmed via {method}!\n\nPay when you arrive at *{store}*.")
    
    send_buttons(
        to,
        "Thank you for choosing Farm2Cook! 🌿",
        [
            {"id": "menu_catalog", "title": "🛒 Another Order"},
            {"id": "rate_exp", "title": "⭐ Rate Us"},
            {"id": "contact_store", "title": "📞 Contact Store"},
        ]
    )
    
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

    if state == "checkout_name":
        handle_checkout_name(to, session, body.strip())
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
        traceback.print_exc()
        return {"status": "ok"}
