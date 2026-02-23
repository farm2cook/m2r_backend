"""
API Router
"""
from fastapi import APIRouter

from app.api.endpoints import (
    auth, users, products, orders, customers, invoices, payments, 
    whatsapp, locations, catalog, sales, promotions, cms, settings, 
    reports, partner_pricing, analytics, test_history, vault, notifications, categories, menus,
    customer_groups
)

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["authentication"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(customers.router, prefix="/customers", tags=["customers"])
api_router.include_router(customer_groups.router, prefix="/customer-groups", tags=["customer-groups"])
api_router.include_router(products.router, prefix="/products", tags=["products"])
api_router.include_router(orders.router, prefix="/orders", tags=["orders"])
api_router.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
api_router.include_router(payments.router, prefix="/payments", tags=["payments"])
api_router.include_router(whatsapp.router, prefix="/whatsapp", tags=["whatsapp"])
api_router.include_router(partner_pricing.router, prefix="/partner-pricing", tags=["partner-pricing"])
api_router.include_router(categories.router, prefix="/categories", tags=["categories"])

# New Modules
api_router.include_router(locations.router, prefix="/locations", tags=["locations"])
api_router.include_router(catalog.router, prefix="/catalog", tags=["catalog"])
api_router.include_router(sales.router, prefix="/sales", tags=["sales"])
api_router.include_router(promotions.router, prefix="/promotions", tags=["promotions"])
api_router.include_router(cms.router, prefix="/cms", tags=["cms"])
api_router.include_router(settings.router, prefix="/settings", tags=["settings"])
api_router.include_router(reports.router, prefix="/reports", tags=["reports"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(test_history.router, prefix="/test-history", tags=["test-history"])
api_router.include_router(vault.router, prefix="/vault", tags=["vault"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["notifications"])
api_router.include_router(menus.router, prefix="/menus", tags=["menus"])
