from typing import Any, Dict
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.api import deps
from app.models.order import Order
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
    total_sales = db.query(func.sum(Order.total_amount)).filter(Order.status != "cancelled").scalar() or 0.0
    order_count = db.query(func.count(Order.id)).filter(Order.status != "cancelled").scalar() or 0
    product_count = db.query(func.count(Product.id)).scalar() or 0
    customer_count = db.query(func.count(Customer.id)).scalar() or 0
    
    # Recent orders
    recent_orders = db.query(Order).order_by(Order.created_at.desc()).limit(5).all()
    
    return {
        "financials": {
            "total_sales": total_sales,
            "average_order_value": total_sales / order_count if order_count > 0 else 0
        },
        "counts": {
            "orders": order_count,
            "products": product_count,
            "customers": customer_count
        },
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

