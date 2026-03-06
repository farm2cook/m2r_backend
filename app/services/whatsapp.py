import requests
from twilio.rest import Client
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class WhatsAppService:
    def __init__(self):
        # Twilio Config
        self.twilio_enabled = all([
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_WHATSAPP_NUMBER
        ]) and "mock" not in (settings.TWILIO_ACCOUNT_SID or "").lower()
        
        # Meta Cloud API Config
        self.meta_enabled = all([
            settings.WHATSAPP_PHONE_NUMBER_ID,
            settings.WHATSAPP_ACCESS_TOKEN
        ])
        
        self.enabled = self.twilio_enabled or self.meta_enabled
        
        if self.twilio_enabled:
            self.twilio_client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, timeout=10)
            self.twilio_from = f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}"
        
        if not self.enabled:
            logger.warning("WhatsApp credentials missing (Twilio or Meta). WhatsApp Service is in mock mode.")

    def send_message(self, to: str, body: str) -> bool:
        """
        Send a WhatsApp message using Meta Cloud API (preferred) or Twilio.
        """
        if not self.enabled:
            logger.info(f"[MOCK WHATSAPP] To: {to} | Body: {body}")
            return True

        # Clean phone number (remove whatsapp: prefix if present, ensure E.164)
        clean_to = to.replace("whatsapp:", "").replace("+", "")

        if self.meta_enabled:
            return self._send_meta_message(clean_to, body)
        elif self.twilio_enabled:
            return self._send_twilio_message(to, body)
        
        return False

    def _send_meta_message(self, to: str, body: str) -> bool:
        url = f"https://graph.facebook.com/v18.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "text",
            "text": {"preview_url": False, "body": body}
        }
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            response.raise_for_status()
            logger.info(f"Meta WhatsApp message sent: {response.json().get('messages', [{}])[0].get('id')}")
            return True
        except Exception as e:
            logger.error(f"Failed to send Meta WhatsApp message: {e}")
            return False

    def _send_twilio_message(self, to: str, body: str) -> bool:
        try:
            # Ensure 'to' has whatsapp: prefix for Twilio
            twilio_to = to if to.startswith("whatsapp:") else f"whatsapp:{to}"
            message = self.twilio_client.messages.create(
                body=body,
                from_=self.twilio_from,
                to=twilio_to
            )
            logger.info(f"Twilio WhatsApp message sent: {message.sid}")
            return True
        except Exception as e:
            logger.error(f"Failed to send Twilio WhatsApp message: {e}")
            return False

    def send_template_message(self, to: str, template_name: str, language_code: str = "en_US", components: list = None) -> bool:
        """
        Send a WhatsApp template message (Meta Cloud API only).
        """
        if not self.meta_enabled:
            logger.warning("Template messages require Meta Cloud API credentials.")
            return self.send_message(to, f"[TEMPLATE: {template_name}]")

        clean_to = to.replace("whatsapp:", "").replace("+", "")
        url = f"https://graph.facebook.com/v18.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        headers = {
            "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": clean_to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language_code},
                "components": components or []
            }
        }
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=10)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"Failed to send Meta Template message: {e}")
            return False

    def send_order_confirmation(self, to: str, order_id: int, total: float):
        body = f"✅ Farm2Cook B2B: Purchase Order #{order_id} has been confirmed. Total: ${total}. Our team will update you on dispatch soon."
        return self.send_message(to, body)

    def send_delivery_alert(self, to: str, order_id: int):
        body = f"🚚 Farm2Cook B2B Notification: Order #{order_id} has been dispatched and is out for delivery."
        return self.send_message(to, body)

    def send_invoice_notification(self, to: str, invoice_id: int, amount: float, due_date: str):
        body = f"📄 Farm2Cook B2B: Invoice #{invoice_id} is generated. Amount Due: ${amount}. Payment Terms: Due by {due_date}."
        return self.send_message(to, body)

    def send_interactive_buttons(self, to: str, body: str, buttons: list) -> bool:
        # For Meta, this would be a different payload, but for now we fallback to text
        return self.send_message(to, body)

    def send_list_message(self, to: str, body: str, button_text: str, sections: list) -> bool:
        # For Meta, this would be a different payload, but for now we fallback to text
        return self.send_message(to, body)

whatsapp_service = WhatsAppService()
