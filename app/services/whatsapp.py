from twilio.rest import Client
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

class WhatsAppService:
    def __init__(self):
        self.enabled = all([
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
            settings.TWILIO_WHATSAPP_NUMBER
        ]) and "mock" not in settings.TWILIO_ACCOUNT_SID.lower()
        if self.enabled:
            self.client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN, timeout=10)
            self.from_number = f"whatsapp:{settings.TWILIO_WHATSAPP_NUMBER}"
        else:
            logger.warning("Twilio credentials missing. WhatsApp Service is in mock mode.")
            self.client = None

    def send_message(self, to: str, body: str) -> bool:
        """
        Send a WhatsApp message.
        """
        if not self.enabled:
            logger.info(f"[MOCK WHATSAPP] To: {to} | Body: {body}")
            return True

        try:
            message = self.client.messages.create(
                body=body,
                from_=self.from_number,
                to=f"whatsapp:{to}"
            )
            logger.info(f"WhatsApp message sent: {message.sid}")
            return True
        except Exception as e:
            logger.error(f"Failed to send WhatsApp message: {e}")
            return False

    def send_order_confirmation(self, to: str, order_id: int, total: float):
        body = f"✅ Farm2Cook B2B: Purchase Order #{order_id} has been confirmed. Total dynamic amount: ${total}. Our team will update you on dispatch soon."
        return self.send_message(to, body)

    def send_delivery_alert(self, to: str, order_id: int):
        body = f"🚚 Farm2Cook B2B Notification: Order #{order_id} has been dispatched and is out for delivery. Please ensure receiving staff is available."
        return self.send_message(to, body)

    def send_invoice_notification(self, to: str, invoice_id: int, amount: float, due_date: str):
        body = f"📄 Farm2Cook B2B: Invoice #{invoice_id} is generated. Amount Due: ${amount}. Payment Terms: Due by {due_date}."
        return self.send_message(to, body)

whatsapp_service = WhatsAppService()
