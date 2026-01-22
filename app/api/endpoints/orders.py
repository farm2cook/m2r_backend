from typing import Any, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from datetime import datetime, timedelta
from app import models, schemas
from app.api import deps
from app.models.order import OrderStatus
from app.services.whatsapp import whatsapp_service
from app.services.invoice import invoice_service
from app.services.stock_predictor import stock_predictor
from app.services.pricing import pricing_service

router = APIRouter()


@router.get("/", response_model=List[schemas.order.Order])
def read_orders(
    db: Session = Depends(deps.get_db),
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Retrieve orders.
    """
    try:
        from sqlalchemy.orm import joinedload
        query = db.query(models.Order).options(joinedload(models.Order.items))
        
        # Security: Partners see only their orders
        if getattr(current_user, "identity_type", None) == "partner":
            query = query.filter(models.Order.customer_id == current_user.id)
            
        orders = query.offset(skip).limit(limit).all()
        return orders
    except Exception as e:
        import traceback
        with open("d:\\projects\\meat-backed\\api_error.log", "w") as f:
            f.write(traceback.format_exc())
            # Also try to log the first order's dict dump if possible
            try:
                f.write("\n\nFirst Order Data: " + str(orders[0].__dict__))
            except:
                pass
        raise HTTPException(status_code=500, detail="Check Log")


@router.post("/", response_model=schemas.order.Order)
def create_order(
    *,
    db: Session = Depends(deps.get_db),
    order_in: schemas.order.OrderCreate,
    current_user: Any = Depends(deps.get_current_active_user),
) -> Any:
    """
    Create new order.
    - If Partner: Automatically uses their business profile.
    - If Staff: Uses the customer_id provided in the payload.
    - Location: Optional. Validated against customer's allowed locations.
    """
    # 1. Resolve Customer Identity
    if getattr(current_user, "identity_type", None) == "partner":
        # Partner identity is the Customer model itself
        customer = current_user
    else:
        # Staff is creating order on behalf of a customer
        if not order_in.customer_id:
            raise HTTPException(status_code=400, detail="customer_id is required for staff-created orders")
        customer = db.query(models.Customer).filter(models.Customer.id == order_in.customer_id).first()
        if not customer:
            raise HTTPException(status_code=404, detail="Customer not found")
    
    # 2. Safety Gate: Business must be Verified
    if not customer.is_verified or customer.status != "verified":
        raise HTTPException(
            status_code=403, 
            detail="Business account not verified. Please submit your business records and wait for admin approval."
        )
    if not customer.is_verified or customer.status != "verified":
        raise HTTPException(
            status_code=403, 
            detail="Business account not verified. Please submit your business records and wait for admin approval."
        )

    # 2b. Validate Location (if provided)
    if order_in.location_id:
        location = db.query(models.Location).filter(
            models.Location.id == order_in.location_id,
            models.Location.customer_id == customer.id
        ).first()
        if not location:
            raise HTTPException(status_code=400, detail="Invalid location_id for this customer")
    
    # 2. Validate Items and Calculate Total
    total_amount = 0.0
    items_to_create = []

    for item_in in order_in.items:
        product = db.query(models.Product).filter(models.Product.id == item_in.product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item_in.product_id} not found")
            
        variant = None
        if item_in.variant_id:
            variant = db.query(models.ProductVariant).filter(
                models.ProductVariant.id == item_in.variant_id,
                models.ProductVariant.product_id == product.id
            ).first()
            if not variant:
                raise HTTPException(status_code=404, detail=f"Variant {item_in.variant_id} not found for product {product.name}")

        # Check Stock (Variant Level if selected, otherwise Product Level)
        stock_target = variant if variant else product
        if stock_target.stock_quantity < item_in.quantity:
            target_name = f"{product.name} ({variant.sku})" if variant else product.name
            raise HTTPException(
                status_code=400, 
                detail=f"Not enough stock for {target_name}. Only {stock_target.stock_quantity} available."
            )
        
        # Check MOQ
        if product.min_order_quantity > item_in.quantity:
            raise HTTPException(
                status_code=400, 
                detail=f"Minimum order quantity for {product.name} is {product.min_order_quantity} {product.unit}"
            )
        
        # Calculate price (passing variant_id)
        unit_price = pricing_service.calculate_unit_price(
            db, product, customer, item_in.quantity, variant_id=item_in.variant_id
        )
        
        item_total = unit_price * item_in.quantity
        total_amount += item_total
        
        # Prepare OrderItem
        items_to_create.append({
            "product_id": item_in.product_id,
            "variant_id": item_in.variant_id,
            "quantity": item_in.quantity,
            "unit_price": unit_price,
            "total_price": item_total,
            "stock_target": stock_target # Reference for deduction
        })

    # 3. Handle Promotion/Coupon (NEW)
    promotion = None
    discount_amount = 0.0
    if order_in.promo_code:
        promotion = db.query(models.Promotion).filter(
            models.Promotion.code == order_in.promo_code,
            models.Promotion.is_active == True
        ).first()
        
        if not promotion:
            raise HTTPException(status_code=400, detail="Invalid or inactive promotion code")
            
        # Check Dates
        now = datetime.utcnow()
        if promotion.start_date and now < promotion.start_date:
            raise HTTPException(status_code=400, detail="Promotion not yet started")
        if promotion.end_date and now > promotion.end_date:
            raise HTTPException(status_code=400, detail="Promotion has expired")
            
        # Check Usage Limit
        if promotion.usage_limit is not None and promotion.usage_count >= promotion.usage_limit:
            raise HTTPException(status_code=400, detail="Promotion usage limit reached")
            
        # Calculate Discount
        if promotion.discount_type == "percentage":
            discount_amount = (promotion.discount_value / 100.0) * total_amount
        else: # fixed
            discount_amount = promotion.discount_value
            
        # Ensure discount doesn't exceed total
        discount_amount = min(discount_amount, total_amount)
        total_amount -= discount_amount

    # 4. Financial Safety Gate: Credit Limit & Wallet Balance Enforcement
    # Allow a small buffer (e.g. $1) for floating point precision if needed
    buying_power = (customer.credit_limit - customer.current_balance) + customer.wallet_balance
    
    if total_amount > (buying_power + 0.01):
        raise HTTPException(
            status_code=403,
            detail=f"Insufficient funds. Credit limit available: ${customer.credit_limit - customer.current_balance}, "
                   f"Vault balance: ${customer.wallet_balance}, Total Buying Power: ${buying_power}. "
                   f"Order total: ${total_amount}. Please deposit more funds or settle invoices."
        )

    # 4. Step A: Persist Order Shell
    order = models.Order(
        customer_id=order_in.customer_id,
        total_amount=total_amount,
        discount_amount=discount_amount,
        promotion_id=promotion.id if promotion else None,
        status=OrderStatus.PENDING,
        notes=order_in.notes,
        payment_terms=order_in.payment_terms,
        po_number=order_in.po_number,
        location_id=order_in.location_id,
        wallet_amount_used=0.0 # Will be populated on Confirmation
    )
    db.add(order)

    # Increment Promotion usage count
    if promotion:
        promotion.usage_count += 1
        db.add(promotion)

    db.flush() # Get ID for OrderItems

    # 4. Step B: Add Items & Deduct Stock
    for item_data in items_to_create:
        stock_target = item_data.pop("stock_target")
        # Deduct Stock (Works for both Product and ProductVariant models)
        stock_target.stock_quantity -= item_data["quantity"]
        db.add(stock_target)
        
        # Create Item
        order_item = models.OrderItem(**item_data, order_id=order.id)
        db.add(order_item)

    # 5. Finalize Transaction
    db.commit()
    db.refresh(order)

    # 6. Check for Low Stock Alerts (Predictive)
    low_stock_warnings = []
    for item in order.items:
        prediction = stock_predictor.predict_days_remaining(db, item.product_id)
        if prediction["days_remaining"] <= 3:
            low_stock_warnings.append({
                "product_id": item.product_id,
                "name": item.product.name,
                "days_left": prediction["days_remaining"]
            })
    
    # We can attach this to the response if the schema supports it, 
    # or log it for management. In this MVP, we'll log it and let it be 
    # part of the response object if schema is flexible.
    if low_stock_warnings:
        print(f"LOW STOCK WARNINGS: {low_stock_warnings}")

    # --- AUTOMATIC INVOICE GENERATION ---
    try:
        # Create Invoice Record
        invoice = models.Invoice(
            customer_id=order.customer_id,
            order_id=order.id,
            amount_due=order.total_amount,
            due_date=datetime.utcnow() + timedelta(days=30),
            status="draft"
        )
        db.add(invoice)
        db.flush()

        # Generate PDF
        items = db.query(models.OrderItem).filter(models.OrderItem.order_id == order.id).all()
        pdf_url = invoice_service.generate_pdf(invoice, order.customer, items)
        invoice.pdf_url = pdf_url
        
        db.commit()
    except Exception as e:
        # We don't want to fail the order if invoice generation fails
        # but we should log it.
        print(f"FAILED TO GENERATE AUTO-INVOICE: {e}")
        db.rollback()

    return order


@router.get("/{order_id}", response_model=schemas.order.Order)
def read_order(
    order_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Get order by ID.
    """
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    # Ownership check
    if getattr(current_user, "identity_type", None) == "partner":
        if order.customer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized to view this order")
            
    return order

@router.put("/{order_id}", response_model=schemas.order.Order)
def update_order(
    *,
    db: Session = Depends(deps.get_db),
    order_id: int,
    order_in: schemas.order.OrderUpdate,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Update order status or details.
    """
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    update_data = order_in.dict(exclude_unset=True)
    old_status = order.status
    new_status = update_data.get("status")
    
    # 1. Update Order
    for field, value in update_data.items():
        setattr(order, field, value)
    
    db.add(order)
    
    # 2. Record Status Change
    if new_status and new_status != old_status:
        # Note: OrderStatusUpdate.changed_by_id assumes a User.id. 
        # With split identity, we should ideally have a string identifier or handle both.
        # For now, if staff, use staff.id. If partner, we'll use 0 or mark as 'System/Partner' 
        # because the column is Integer.
        changer_id = current_user.id if getattr(current_user, "identity_type", None) == "staff" else None
        
        status_update = models.OrderStatusUpdate(
            order_id=order.id,
            old_status=old_status,
            new_status=new_status,
            changed_by_id=changer_id,
            notes=f"Updated via API by {getattr(current_user, 'email', 'Unknown')}"
        )
        db.add(status_update)

        # 2.5 Financial Logic: Update Customer Balance
        # B2B: Confirmed order counts against credit balance.
        # Cancelled order (if previously confirmed) reverses it.
        customer = order.customer
        if customer and customer.customer_type == "b2b":
            if new_status == OrderStatus.CONFIRMED and old_status != OrderStatus.CONFIRMED:
                # 1. Deduct from Wallet first
                wallet_used = min(customer.wallet_balance, order.total_amount)
                if wallet_used > 0:
                    customer.wallet_balance -= wallet_used
                    order.wallet_amount_used = wallet_used
                    # Log wallet transaction
                    db.add(models.WalletTransaction(
                        customer_id=customer.id,
                        amount=-wallet_used,
                        transaction_type="payment",
                        reference_id=f"Order #{order.id}",
                        notes=f"Payment for order #{order.id}"
                    ))
                
                # 2. Add remaining to debt (current_balance)
                remaining_amount = order.total_amount - wallet_used
                customer.current_balance += remaining_amount
                
                db.add(customer)
                db.add(order)
            elif new_status == OrderStatus.CANCELLED and old_status == OrderStatus.CONFIRMED:
                # 1. Refund the wallet portion
                if order.wallet_amount_used > 0:
                    customer.wallet_balance += order.wallet_amount_used
                    db.add(models.WalletTransaction(
                        customer_id=customer.id,
                        amount=order.wallet_amount_used,
                        transaction_type="refund",
                        reference_id=f"Order #{order.id}",
                        notes=f"Refund for cancelled order #{order.id}"
                    ))
                
                # 2. Reverse the debt portion
                debt_portion = order.total_amount - order.wallet_amount_used
                customer.current_balance -= debt_portion
                if customer.current_balance < 0: customer.current_balance = 0
                
                db.add(customer)
        
        # 3. Trigger WhatsApp Notification
        customer = order.customer
        if customer and customer.phone:
            if new_status == OrderStatus.CONFIRMED:
                whatsapp_service.send_order_confirmation(customer.phone, order.id, order.total_amount)
            elif new_status == OrderStatus.OUT_FOR_DELIVERY:
                whatsapp_service.send_delivery_alert(customer.phone, order.id)
            elif new_status == OrderStatus.DELIVERED:
                whatsapp_service.send_message(customer.phone, f"✅ Order #{order.id} has been delivered. Enjoy!")

    db.commit()
    db.refresh(order)
    return order


@router.delete("/{order_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_order(
    *,
    db: Session = Depends(deps.get_db),
    order_id: int,
    current_user: models.User = Depends(deps.get_current_active_user),
):
    """
    Delete an order and restore stock levels.
    - Only PENDING orders can be deleted by Partners.
    - Staff/Admins can delete orders in any state (but stock restoration still applies).
    - If an order has a paid invoice, deletion is forbidden.
    """
    order = db.query(models.Order).filter(models.Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    # 1. Authorization & State Check
    if getattr(current_user, "identity_type", None) == "partner":
        if order.customer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized to delete this order")
        if order.status != OrderStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot delete order in '{order.status}' state. Please contact support or request cancellation."
            )
    else:
        # Staff/Admin
        if getattr(current_user, "role", None) not in ["admin", "staff"]:
            raise HTTPException(status_code=403, detail="Not authorized to delete orders")

    # 2. Check for Paid Invoices
    for invoice in order.invoices:
        if invoice.status == "paid":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete an order with a paid invoice."
            )

    # 3. Restore Stock Levels
    # If the order was confirmed, we should also arguably reverse the customer balance
    # but the primary requirement is stock restoration.
    for item in order.items:
        product = item.product
        if product:
            product.stock_quantity += item.quantity
            db.add(product)

    # 4. Reverse Customer Balance (only if it was CONFIRMED and B2B)
    customer = order.customer
    if customer and customer.customer_type == "b2b":
        if order.status == OrderStatus.CONFIRMED:
            # Reverse wallet usage
            if order.wallet_amount_used > 0:
                customer.wallet_balance += order.wallet_amount_used
                db.add(models.WalletTransaction(
                    customer_id=customer.id,
                    amount=order.wallet_amount_used,
                    transaction_type="refund",
                    reference_id=f"Order #{order.id} (deletion)",
                    notes=f"Refund for deleted order #{order.id}"
                ))
            
            # Reverse debt portion
            debt_portion = order.total_amount - order.wallet_amount_used
            customer.current_balance -= debt_portion
            if customer.current_balance < 0:
                customer.current_balance = 0
            db.add(customer)

    # 5. Perform Deletion
    # cascade="all, delete-orphan" on models.Order handles OrderItem and OrderStatusUpdate
    db.delete(order)
    db.commit()
