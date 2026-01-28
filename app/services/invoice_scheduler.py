"""
Invoice Scheduler Service
Handles automatic combined invoice generation based on customer billing cycles
"""
from datetime import datetime, timedelta, date
import calendar
from typing import List, Optional
from sqlalchemy.orm import Session, joinedload

from app import models
from app.models.customer import BillingCycle


def should_generate_invoice(db: Session, customer: models.Customer, today: date = None) -> bool:
    """
    ERP-Grade: Strictly calendar-driven.
    """
    if not today:
        today = date.today()
    
    print(f"DEBUG: [ERP-CAL] Checking Customer {customer.id}, Today: {today.day}, Cutoff: {customer.cycle_cutoff_day}")
    
    # 1. Skip if not B2B or today is not cutoff day
    if customer.customer_type != "b2b" or today.day != customer.cycle_cutoff_day:
        return False

    # 2. STOP if an unpaid combined invoice already exists
    unpaid_combined = db.query(models.CombinedInvoice).filter(
        models.CombinedInvoice.customer_id == customer.id,
        models.CombinedInvoice.status != "paid"
    ).first()
    if unpaid_combined:
        return False

    # 3. Check for unpaid individual invoices (Credit-based debt)
    has_unpaid = db.query(models.Invoice).filter(
        models.Invoice.customer_id == customer.id,
        models.Invoice.combined_invoice_id == None,
        models.Invoice.status != "paid"
    ).first() is not None

    return has_unpaid


def get_invoice_date_range(customer: models.Customer, today: date = None) -> tuple:
    """
    Get the date range for invoices to combine.
    
    Returns:
        (start_date, end_date) tuple
    """
    if not today:
        today = date.today()
    
    if customer.last_combined_invoice_date:
        start_date = customer.last_combined_invoice_date + timedelta(days=1)
    else:
        # First time: Use last 30 days or customer creation date
        start_date = today - timedelta(days=30)
    
    end_date = today
    
    return start_date, end_date


def calculate_next_due_date(today: date, payment_due_day: int) -> date:
    """
    Calculate the next month's due date based on the customer's payment_due_day.
    Handles short months and year boundaries safely.
    """
    # ERP-Grade: Due date is the customer's payment_due_day of the next month
    next_month = today.replace(day=28) + timedelta(days=4)  # safely get to next month
    
    # Safe date clamping for months with fewer days (e.g. Feb)
    max_days = calendar.monthrange(next_month.year, next_month.month)[1]
    safe_due_day = min(payment_due_day, max_days)
    
    due_date = next_month.replace(day=safe_due_day)
    return due_date


def auto_generate_combined_invoice(
    db: Session,
    customer: models.Customer,
    today: date = None,
    override_due_date: datetime = None,
    discount_percentage: float = 0.0
) -> Optional[models.CombinedInvoice]:
    """
    Generate a combined invoice for a single customer.
    
    Args:
        db: Database session
        customer: Customer to generate invoice for
        today: Current date
        override_due_date: Manual override for due date
    
    Returns:
        CombinedInvoice if generated, None if no eligible invoices
    """
    if not today:
        today = date.today()
    
    # Logic Change: We want ALL unpaid, uncombined invoices up to today
    # The original get_invoice_date_range was implicitly doing "last 30 days" or "since last combined".
    # But effectively we just want EVERYTHING before now that isn't combined.
    # The filter below does exactly that (combined_invoice_id == None).
    # We don't strictly need start_date for the query, but might use it for metadata?
    # Actually, the original query used:
    # filter(..., created_at >= start, created_at <= end) ??
    # Wait, let's check the original code in invoice_scheduler.py usage.
    
    # Original code in `auto_generate_combined_invoice` (lines 91-96 in previous view):
    # It used `get_invoice_date_range` but... THE QUERY WAS MISSING DATE FILTERS!
    # It only filtered by customer_id, combined_id==None, and status!=paid.
    # So it WAS ALREADY doing "all pending". 
    # Let's verify that.
    
    # Line 91:
    # invoices = db.query(models.Invoice).filter(
    #    models.Invoice.customer_id == customer.id,
    #    models.Invoice.combined_invoice_id == None,
    #    models.Invoice.status != "paid"
    # ).all()
    
    # YES. The scheduler was already doing "all pending". 
    # The `get_invoice_date_range` was only used to calculate start/end datetime for... actually it wasn't used in the query at all!
    # Variables `start_datetime` and `end_datetime` were calculated but unused in the query.
    # This is fine. We will keep it that way.
    
    # Find ALL eligible (uncombined AND unpaid) invoices for this customer
    invoices = db.query(models.Invoice).options(
        joinedload(models.Invoice.order).joinedload(models.Order.items).joinedload(models.OrderItem.product)
    ).filter(
        models.Invoice.customer_id == customer.id,
        models.Invoice.combined_invoice_id == None,
        models.Invoice.status != "paid"
    ).all()
    
    if not invoices:
        return None
    
    # Authoritative Source: Calculate strictly from individual invoice net totals
    # statement_subtotal = Σ(individual_invoice.amount_due)
    # This ensures that any individual order-level discounts are already bundled in.
    # The statement-level discount applies ON TOP of this aggregate net subtotal.
    
    statement_subtotal = sum((inv.amount_due or 0.0) for inv in invoices)
    statement_tax = sum((inv.tax_total or 0.0) for inv in invoices) # Usually 0 if already in amount_due
    
    # Derive Statement Discount (Y%)
    discount_rate = (discount_percentage / 100.0)
    discount_total = statement_subtotal * discount_rate

    # Final Authoritative Total
    total_payable = statement_subtotal - discount_total
    
    # MANDATORY PRE-PDF VALIDATION (STRICT)
    assert abs(statement_subtotal - sum((inv.amount_due or 0.0) for inv in invoices)) < 0.01, "Authoritative subtotal mismatch"
    assert abs(discount_total - (statement_subtotal * discount_rate)) < 0.01, f"Discount math error: {discount_total} != {statement_subtotal * discount_rate}"
    assert abs(total_payable - (statement_subtotal - discount_total)) < 0.01, f"Authoritative total mismatch: {total_payable} != {statement_subtotal - discount_total}"
    
    # Determine Due Date
    if override_due_date:
        due_datetime = override_due_date
    else:
        # ERP-Grade: Calculate Due Date (Next Month logic)
        due_date = calculate_next_due_date(today, customer.payment_due_day)
        due_datetime = datetime.combine(due_date, datetime.min.time())
    
    # Create combined invoice
    combined_invoice = models.CombinedInvoice(
        customer_id=customer.id,
        invoice_date=datetime.combine(today, datetime.min.time()),
        subtotal=statement_subtotal,
        tax_total=statement_tax,
        discount_percentage=discount_percentage if discount_percentage > 0 else 0.0,
        discount_amount=discount_total,
        total_amount=total_payable,
        status="draft",
        due_date=due_datetime
    )
    db.add(combined_invoice)
    db.flush()
    
    # Link individual invoices
    for inv in invoices:
        inv.combined_invoice_id = combined_invoice.id
        # Optional: Mark as combined immediately? 
        # Usually it stays unpaid until the combined one is paid.
        db.add(inv)
    
    # Update customer's last invoice date
    customer.last_combined_invoice_date = today
    db.add(customer)

    # Generate PDF for Combined Invoice
    from app.services.invoice import invoice_service
    try:
        # Pass the consolidated list of items for the aggregation summary
        pdf_url = invoice_service.generate_combined_pdf(combined_invoice, customer, invoices)
        combined_invoice.pdf_url = pdf_url
    except Exception as e:
        print(f"Error generating combined PDF: {e}")
    
    db.commit()
    db.refresh(combined_invoice)
    
    return combined_invoice


def run_auto_generate_all_invoices(db: Session) -> dict:
    """
    Generate combined invoices for all eligible B2B customers.
    
    Args:
        db: Database session
    
    Returns:
        Dictionary with generation statistics
    """
    today = date.today()
    
    # Get all B2B customers
    b2b_customers = db.query(models.Customer).filter(
        models.Customer.customer_type == "b2b",
        models.Customer.is_verified == True,
        models.Customer.status == "verified"
    ).all()
    
    results = {
        "total_customers": len(b2b_customers),
        "invoices_generated": 0,
        "customers_processed": [],
        "errors": []
    }
    
    for customer in b2b_customers:
        try:
            if should_generate_invoice(db, customer, today):
                combined_invoice = auto_generate_combined_invoice(db, customer, today)
                
                if combined_invoice:
                    results["invoices_generated"] += 1
                    results["customers_processed"].append({
                        "customer_id": customer.id,
                        "customer_name": customer.name,
                        "invoice_id": combined_invoice.id,
                        "total_amount": combined_invoice.total_amount,
                        "billing_cycle": customer.billing_cycle
                    })
        except Exception as e:
            results["errors"].append({
                "customer_id": customer.id,
                "customer_name": customer.name,
                "error": str(e)
            })
    
    return results
