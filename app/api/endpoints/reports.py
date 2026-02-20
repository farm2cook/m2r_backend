from typing import Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from sqlalchemy import func, text, cast, Date
from app.api import deps
from app.models.order import Order, OrderStatusUpdate
from app.models.product import Product
from app.models.customer import Customer
from app.models.user import User

router = APIRouter()

@router.get("/summary", response_model=Dict[str, Any])
def get_reports_summary(db: Session = Depends(deps.get_db)):
    """
    Get aggregated report data for the admin panel.
    Optimized: Consolidated multiple counts and sums into fewer queries.
    """
    # Financials
    total_sales = db.query(func.sum(Order.total_amount)).filter(Order.status != "cancelled").scalar() or 0.0
    order_count = db.query(func.count(Order.id)).filter(Order.status != "cancelled").scalar() or 0
    
    # Counts
    product_count = db.query(func.count(Product.id)).scalar() or 0
    customer_count = db.query(func.count(Customer.id)).scalar() or 0
    
    # --- New Metrics ---
    from app.models.invoice import Invoice
    
    # Pending Invoices: Amount due where status is not paid/void
    pending_invoices_query = db.query(
        func.count(Invoice.id).label("count"),
        func.sum(Invoice.amount_due).label("amount")
    ).filter(Invoice.status.in_(["draft", "sent", "overdue"]))
    
    pending_inv_result = pending_invoices_query.first()
    pending_invoices_count = pending_inv_result.count if pending_inv_result else 0
    pending_invoices_amount = pending_inv_result.amount if pending_inv_result and pending_inv_result.amount else 0.0

    # Low Stock: Products with stock <= 10
    low_stock_count = db.query(func.count(Product.id)).filter(Product.stock_quantity <= 10).scalar() or 0
    
    # Active Deliveries: Shipped or Out for Delivery
    active_deliveries_count = db.query(func.count(Order.id)).filter(Order.status.in_(["shipped", "out_for_delivery"])).scalar() or 0
    
    # Need Verification: Customers with status 'submitted' or Orders pending (simplified to customers for now)
    need_verification_count = db.query(func.count(Customer.id)).filter(Customer.status == "submitted").scalar() or 0

    # Top Customers (Top 5 by total spend)
    top_customers = db.query(
        Customer.name,
        func.sum(Order.total_amount).label("total_spent"),
        func.count(Order.id).label("order_count")
    ).join(Order).filter(Order.status != "cancelled").group_by(Customer.id).order_by(func.sum(Order.total_amount).desc()).limit(5).all()

    # Revenue by Category
    # Grouping by Product.category string column
    revenue_by_category = db.query(
        Product.category,
        func.sum(Order.total_amount).label("total_sales") # Approximation: using Order total might duplicate if one order has multiple categories. 
        # Correct way: Query OrderItem -> Product -> Category
    ).join(Order.items).join(Product).filter(Order.status != "cancelled").group_by(Product.category).all()
    
    # Fix Revenue by Category: User OrderItem total_price for accuracy
    from app.models.order import OrderItem
    revenue_by_category = db.query(
        func.coalesce(Product.category, "Uncategorized").label("category"),
        func.sum(OrderItem.total_price).label("value")
    ).join(Product).join(Order).filter(Order.status != "cancelled").group_by(Product.category).all()

    # Recent orders
    recent_orders = db.query(Order).order_by(Order.created_at.desc()).limit(5).all()
    
    # Sales History (Last 30 Days)
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)
    
    sales_history = db.query(
        cast(Order.created_at, Date).label("date"),
        func.sum(Order.total_amount).label("total")
    ).filter(
        Order.status != "cancelled",
        Order.created_at >= thirty_days_ago
    ).group_by(cast(Order.created_at, Date)).order_by(cast(Order.created_at, Date)).all()

    # System Activity (Recent Status Updates)
    system_activity = db.query(
        OrderStatusUpdate.new_status,
        OrderStatusUpdate.changed_at,
        Order.id.label("order_id"),
        User.full_name.label("user_name")
    ).join(Order).join(User, OrderStatusUpdate.changed_by_id == User.id).order_by(OrderStatusUpdate.changed_at.desc()).limit(10).all()

    # --- Detailed Metrics for Dashboard ---
    
    # Fulfillment Rate
    total_valid_orders = db.query(func.count(Order.id)).filter(Order.status != "cancelled").scalar() or 0
    fulfilled_orders = db.query(func.count(Order.id)).filter(Order.status == "delivered").scalar() or 0
    fulfillment_rate = (fulfilled_orders / total_valid_orders * 100) if total_valid_orders > 0 else 0.0

    # Active Orders Breakdown
    orders_pending = db.query(func.count(Order.id)).filter(Order.status == "pending").scalar() or 0
    orders_in_delivery = db.query(func.count(Order.id)).filter(Order.status.in_(["out_for_delivery", "shipped"])).scalar() or 0
    
    # Active Deliveries Breakdown
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    deliveries_completed_today = db.query(func.count(Order.id)).filter(
        Order.status == "delivered", 
        Order.updated_at >= today_start
    ).scalar() or 0
    deliveries_in_transit = orders_in_delivery # Same as active orders in delivery
    
    # Critical Alerts - Low Stock Items
    low_stock_items = db.query(Product.name, Product.stock_quantity).filter(Product.stock_quantity <= 10).limit(5).all()

    return {
        "financials": {
            "total_sales": total_sales,
            "average_order_value": total_sales / order_count if order_count > 0 else 0,
            "pending_invoices_amount": pending_invoices_amount,
            "pending_invoices_count": pending_invoices_count,
            "fulfillment_rate": fulfillment_rate,
        },
        "counts": {
            "orders": order_count,
            "products": product_count,
            "customers": customer_count,
            "low_stock": low_stock_count,
            "active_deliveries": active_deliveries_count,
            "need_verification": need_verification_count,
            "orders_pending": orders_pending,
            "orders_in_delivery": orders_in_delivery,
            "deliveries_completed_today": deliveries_completed_today,
            "deliveries_in_transit": deliveries_in_transit,
        },
        "critical_alerts": {
            "low_stock_items": [{"name": i.name, "stock": i.stock_quantity} for i in low_stock_items]
        },
        "top_customers": [
            {
                "name": tc.name,
                "amount": tc.total_spent,
                "orders": tc.order_count
            } for tc in top_customers
        ],
        "revenue_by_category": [
            {
                "name": rc.category,
                "value": rc.value
            } for rc in revenue_by_category
        ],
        "sales_history": [
            {
                "date": str(sh.date),
                "total": sh.total
            } for sh in sales_history
        ],
        "system_activity": [
            {
                "status": sa.new_status,
                "date": sa.changed_at,
                "order_id": sa.order_id,
                "user": sa.user_name
            } for sa in system_activity
        ],
        "recent_orders": [
            {
                "id": o.id, 
                "total": o.total_amount, 
                "status": o.status, 
                "date": o.created_at
            } for o in recent_orders
        ]
    }

@router.get("/sales-history")
def get_sales_history(
    db: Session = Depends(deps.get_db),
    days: int = 7
):
    """
    Get sales history for the last N days.
    """
    sales = db.query(
        func.date(Order.created_at).label("date"),
        func.sum(Order.total_amount).label("total")
    ).group_by(func.date(Order.created_at)).order_by(func.date(Order.created_at)).limit(days).all()
    
    return [{"date": str(s.date), "total": s.total} for s in sales]

@router.get("/top-products")
def get_top_products(
    db: Session = Depends(deps.get_db),
    limit: int = 5
):
    """
    Get top selling products.
    """
    from app.models.order import OrderItem
    top_products = db.query(
        Product.name,
        func.sum(OrderItem.quantity).label("total_sold")
    ).join(OrderItem).group_by(Product.name).order_by(func.sum(OrderItem.quantity).desc()).limit(limit).all()
    
    return [{"name": p.name, "amount": p.total_sold} for p in top_products]

