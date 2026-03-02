from .order import (
    Order, OrderCreate, OrderUpdate, 
    OrderItem, OrderItemCreate, OrderItemUpdate, 
    OrderStatusUpdate, OrderStatusUpdateCreate
)
from .invoice import (
    Invoice, InvoiceCreate, InvoiceUpdate, 
    Payment, PaymentCreate, PaymentUpdate, 
    CombinedInvoice, CombinedInvoiceCreate,
    ConsolidatedInvoiceRequest, CreditNote, CreditNoteCreate
)
from .sales_extras import (
    ShipmentOut, ShipmentCreate, ShipmentUpdate, 
    GiftCardOut, GiftCardCreate, GiftCardUpdate, GiftCardRedeem
)

# Compatibility Aliases
Shipment = ShipmentOut
GiftCard = GiftCardOut
