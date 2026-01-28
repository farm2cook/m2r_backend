from typing import Any, List, Optional
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app import models, schemas
from app.api import deps
from app.models.customer import BillingCycle
from app.services.invoice import invoice_service
from app.services.whatsapp import whatsapp_service
from app.services.invoice_scheduler import auto_generate_combined_invoice, run_auto_generate_all_invoices

router = APIRouter()


@router.get("/", response_model=List[schemas.invoice.Invoice])
def read_invoices(
    db: Session = Depends(deps.get_db),
    skip: int = 0,
    limit: int = 100,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Retrieve invoices.
    """
    invoices = db.query(models.Invoice).offset(skip).limit(limit).all()
    return invoices


@router.post("/generate-daily-combined", response_model=schemas.invoice.CombinedInvoice)
def generate_daily_combined_invoice(
    *,
    db: Session = Depends(deps.get_db),
    customer_id: int,
    date: datetime = None,
    due_date: datetime = None,  # Admin override
    discount_percentage: float = 0.0, # NEW: Discount override
    current_user: models.User = Depends(deps.get_current_active_staff), # Only staff/admin
) -> Any:
    """
    Generate a combined invoice (Statement) for a specific customer.
    Combines ALL unpaid, uncombined invoices into a single statement.
    """
    if not date:
        date = datetime.utcnow()
    
    # Check Customer
    customer = db.query(models.Customer).filter(models.Customer.id == customer_id).first()
    if not customer:
        raise HTTPException(status_code=404, detail="Customer not found")

    # Use the Scheduler Logic (Thick Service, Thin Controller)
    from app.services.invoice_scheduler import auto_generate_combined_invoice
    
    try:
        combined_invoice = auto_generate_combined_invoice(
            db, 
            customer, 
            today=date.date(), 
            override_due_date=due_date,
            discount_percentage=discount_percentage
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error generating invoice: {str(e)}")

    if not combined_invoice:
        raise HTTPException(status_code=404, detail="No eligible unpaid invoices found to combine.")

    return combined_invoice

@router.post("/auto-generate-all")
def auto_generate_all_invoices(
    *,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_staff),
) -> Any:
    """
    Automatically generate combined invoices for all eligible B2B customers based on their billing cycles.
    This endpoint should be called daily (manually or via scheduler).
    
    Returns statistics about invoice generation.
    """
    from app.services.invoice_scheduler import run_auto_generate_all_invoices as generate_all
    
    results = generate_all(db)
    
    return {
        "status": "success",
        "message": f"Generated {results['invoices_generated']} combined invoices for {len(results['customers_processed'])} customers",
        "details": results
    }

    
@router.get("/combined", response_model=List[schemas.invoice.CombinedInvoice])
def read_combined_invoices(
    db: Session = Depends(deps.get_db),
    skip: int = 0,
    limit: int = 100,
    customer_id: Optional[int] = None,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Retrieve combined invoices.
    """
    query = db.query(models.CombinedInvoice)
    if customer_id:
        query = query.filter(models.CombinedInvoice.customer_id == customer_id)
    
    # Security: Partners see only their statements
    if getattr(current_user, "identity_type", None) == "partner":
        query = query.filter(models.CombinedInvoice.customer_id == current_user.id)
        
    return query.offset(skip).limit(limit).all()

@router.get("/combined/{combined_id}", response_model=schemas.invoice.CombinedInvoice)
def read_combined_invoice(
    combined_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Get a specific combined invoice.
    """
    stmt = db.query(models.CombinedInvoice).filter(models.CombinedInvoice.id == combined_id).first()
    if not stmt:
        raise HTTPException(status_code=404, detail="Combined invoice not found")
        
    # Security check
    if getattr(current_user, "identity_type", None) == "partner":
        if stmt.customer_id != current_user.id:
            raise HTTPException(status_code=403, detail="Not authorized to view this statement")
            
    return stmt

@router.post("/", response_model=schemas.invoice.Invoice)
def create_invoice(
     *,
    db: Session = Depends(deps.get_db),
    invoice_in: schemas.invoice.InvoiceCreate,
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    # ERP-Grade: Calculate strictly from line items
    items = []
    if invoice_in.order_id:
        from sqlalchemy.orm import joinedload
        items = db.query(models.OrderItem).options(
            joinedload(models.OrderItem.product)
        ).filter(models.OrderItem.order_id == invoice_in.order_id).all()
        subtotal = sum(item.total_price for item in items)
    else:
        # If no order, we use the provided amount_due as subtotal (rare for single invoices)
        subtotal = invoice_in.amount_due
    
    # Calculate tax (if any - default 0 for now)
    tax_total = 0.0
    
    # Calculate discount
    discount_amount = 0.0
    if invoice_in.discount_percentage > 0:
        discount_amount = subtotal * (invoice_in.discount_percentage / 100)
    
    # Final Total
    final_amount = subtotal - discount_amount + tax_total

    # MANDATORY PRE-PDF VALIDATION
    if items:
        computed_subtotal = sum(i.total_price for i in items)
        assert abs(subtotal - computed_subtotal) < 0.01, f"Subtotal mismatch: {subtotal} != {computed_subtotal}"
    
    assert discount_amount <= subtotal, "Discount cannot exceed subtotal"
    assert abs(final_amount - (subtotal - discount_amount + tax_total)) < 0.01, "Mathematical inconsistency in Invoice total"

    invoice = models.Invoice(
        customer_id=invoice_in.customer_id,
        order_id=invoice_in.order_id,
        subtotal=subtotal,
        tax_total=tax_total,
        discount_percentage=invoice_in.discount_percentage,
        discount_amount=discount_amount,
        amount_due=final_amount,
        due_date=invoice_in.due_date,
        status=invoice_in.status,
        pdf_url=invoice_in.pdf_url
    )
    db.add(invoice)
    db.flush()
    
    # Trigger PDF Generation
    customer = db.query(models.Customer).filter(models.Customer.id == invoice.customer_id).first()
    
    pdf_url = invoice_service.generate_pdf(invoice, customer, items)
    invoice.pdf_url = pdf_url
    
    db.commit()
    db.refresh(invoice)
    return invoice

@router.post("/{invoice_id}/send-whatsapp")
def send_invoice_via_whatsapp(
    invoice_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    customer = invoice.customer
    if not customer.phone:
        raise HTTPException(status_code=400, detail="Customer has no phone number")
    
    # Send message with PDF URL
    msg = f"📄 Invoice #{invoice.id} for ${invoice.amount_due} is ready. View here: {invoice.pdf_url}"
    success = whatsapp_service.send_message(customer.phone, msg)
    
    if success:
        invoice.status = "sent"
        db.commit()
        return {"status": "success", "message": "Invoice sent via WhatsApp"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send WhatsApp message")

@router.post("/{invoice_id}/pay", response_model=schemas.invoice.Invoice)
def pay_invoice(
    invoice_id: int,
    db: Session = Depends(deps.get_db),
    current_user: Any = Depends(deps.get_current_active_user),
) -> Any:
    """
    Mark an invoice as paid and record the transaction.
    """
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    if invoice.status == "paid":
        return invoice
        
    # Financial Logic: Reduce Customer Debt Balance
    customer = invoice.customer
    if customer and customer.customer_type == "b2b":
        customer.current_balance -= invoice.amount_due
        # Avoid negative balance due to rounding
        if customer.current_balance < 0:
            customer.current_balance = 0
        db.add(customer)
            
    # Audit Trail: Record in Payments table
    try:
        user_email = getattr(current_user, "email", "unknown")
        payment = models.Payment(
            customer_id=invoice.customer_id,
            invoice_id=invoice.id,
            amount=invoice.amount_due,
            payment_method="Manual/Direct",
            status="confirmed",
            payment_date=datetime.utcnow(),
            notes=f"Payment for Inv #{invoice.id} recorded by {user_email}"
        )
        db.add(payment)
        db.flush() # Ensure ID generation and buffer population
    except Exception as e:
        print(f"CRITICAL: Failed to create payment record: {e}")
        raise HTTPException(status_code=500, detail=f"Database persistent failure: {str(e)}")

    invoice.status = "paid"
    db.commit()
    db.refresh(invoice)
    return invoice

@router.post("/combined/{combined_id}/pay", response_model=schemas.invoice.CombinedInvoice)
def pay_combined_invoice(
    combined_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_staff),
) -> Any:
    """
    Mark a combined invoice as paid and record the transaction.
    """
    combined = db.query(models.CombinedInvoice).filter(models.CombinedInvoice.id == combined_id).first()
    if not combined:
        raise HTTPException(status_code=404, detail="Combined invoice not found")
    
    if combined.status == "paid":
        return combined

    customer = combined.customer
    if customer and customer.customer_type == "b2b":
        customer.current_balance -= combined.total_amount
        if customer.current_balance < 0:
            customer.current_balance = 0
        db.add(customer)

    # 1. Update linked invoices
    for inv in combined.invoices:
        inv.status = "paid"
        db.add(inv)

    # 2. Record Payment
    try:
        user_email = getattr(current_user, "email", "unknown")
        payment = models.Payment(
            customer_id=combined.customer_id,
            combined_invoice_id=combined.id,
            amount=combined.total_amount,
            payment_method="Manual/Direct",
            status="confirmed",
            payment_date=datetime.utcnow(),
            notes=f"Combined Payment for Statement #{combined.id} recorded by {user_email}"
        )
        db.add(payment)
        db.flush()
    except Exception as e:
        print(f"CRITICAL: Failed to create combined payment record: {e}")
        raise HTTPException(status_code=500, detail=f"Database persistent failure: {str(e)}")

    combined.status = "paid"
    db.commit()
    db.refresh(combined)
    return combined

@router.get("/{invoice_id}", response_model=schemas.invoice.Invoice)
def read_invoice(
    invoice_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    return invoice


@router.put("/{invoice_id}", response_model=schemas.invoice.Invoice)
def update_invoice(
    *,
    invoice_id: int,
    invoice_in: schemas.invoice.InvoiceUpdate,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_user),
) -> Any:
    """
    Update an invoice (limited fields: status, pdf_url, stripe_invoice_id).
    Cannot update paid invoices.
    """
    if current_user.role not in ["admin", "staff"]:
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to update invoices."
        )
    
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    # Prevent updates to paid invoices
    if invoice.status == "paid":
        raise HTTPException(
            status_code=400,
            detail="Cannot update a paid invoice."
        )
    
    update_data = invoice_in.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(invoice, field, value)
    
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice


@router.delete("/{invoice_id}", response_model=schemas.invoice.Invoice)
def delete_invoice(
    *,
    invoice_id: int,
    db: Session = Depends(deps.get_db),
    current_user: models.User = Depends(deps.get_current_active_superuser),
) -> Any:
    """
    Delete (cancel) an invoice.
    Cannot delete paid invoices - use soft delete by marking as cancelled.
    """
    invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    # Prevent deletion of paid invoices
    if invoice.status == "paid":
        raise HTTPException(
            status_code=400,
            detail="Cannot delete a paid invoice. Contact support for refunds."
        )
    
    # Soft delete by marking as cancelled instead of hard delete
    invoice.status = "cancelled"
    db.add(invoice)
    db.commit()
    db.refresh(invoice)
    return invoice


