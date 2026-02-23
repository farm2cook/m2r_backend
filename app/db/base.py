# Import all the models, so that Base has them before being
# imported by Alembic
from app.db.base_class import Base  # noqa
from app.models.user import User  # noqa
from app.models.customer import Customer, Membership, MembershipPlan
from app.models.customer_group import CustomerGroup
from app.models.promotion import Promotion
from app.models.cms import WebPage, BlogPost, Recipe  # noqa
from app.models.settings import Configuration, ShippingMethod, DeliveryZone  # noqa
# New Models
from app.models.catalog import Category, Attribute, AttributeValue, TaxTemplate # noqa
from app.models.location import Location # noqa
from app.models.product import Product  # noqa
from app.models.order import Order, OrderItem, OrderStatusUpdate  # noqa
from app.models.invoice import Invoice, CombinedInvoice, Payment # noqa
from app.models.partner_pricing import PartnerPrice # noqa
from app.models.sales_extras import Shipment, GiftCard # noqa
from app.models.cms import WebPage, BlogPost, Recipe # noqa
from app.models.menu import Menu # noqa
from app.models.notification import Notification # noqa
