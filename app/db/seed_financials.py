
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app import models
from datetime import datetime, timedelta
import random

def seed_financial_history(db: Session):
    print("🌱 Seeding Financial History (Combined Invoices & Payments)...")
    
    # 1. Get Customers and their Invoices
    customers = db.query(models.Customer).all()
    
    for customer in customers:
        # Get individual invoices for this customer
        invoices = db.query(models.Invoice).filter(
            models.Invoice.customer_id == customer.id,
            models.Invoice.combined_invoice_id == None
        ).all()
        
        if not invoices:
            continue
            
        print(f"   Processing Customer: {customer.name} ({len(invoices)} invoices)")
        
        # 2. Randomly create a COMBINED invoice for some customers
        if len(invoices) >= 3 and random.choice([True, False]):
            to_combine = invoices[:3]
            total = sum(inv.amount_due for inv in to_combine)
            
            combined = models.CombinedInvoice(
                customer_id=customer.id,
                invoice_date=datetime.utcnow() - timedelta(days=5),
                total_amount=total,
                status="sent",
                due_date=datetime.utcnow() + timedelta(days=10)
            )
            db.add(combined)
            db.flush()
            
            # Link them
            for inv in to_combine:
                inv.combined_invoice_id = combined.id
                db.add(inv)
            
            # Record a partial payment maybe?
            if random.choice([True, False]):
                payment = models.Payment(
                    customer_id=customer.id,
                    combined_invoice_id=combined.id,
                    amount=total * 0.5,
                    payment_method="Bank Transfer",
                    status="confirmed",
                    payment_date=datetime.utcnow() - timedelta(days=2),
                    notes="Partial payment for statement"
                )
                db.add(payment)
                print(f"      + Created Combined Invoice {combined.id} with partial payment")
        
        # 3. Create individual payments for some uncombined invoices
        uncombined = [inv for inv in invoices if inv.combined_invoice_id == None]
        for inv in uncombined[:2]:
            if random.choice([True, False]):
                payment = models.Payment(
                    customer_id=customer.id,
                    invoice_id=inv.id,
                    amount=inv.amount_due,
                    payment_method="UPI",
                    status="confirmed",
                    payment_date=datetime.utcnow() - timedelta(days=1),
                    notes="Direct invoice payment"
                )
                db.add(payment)
                inv.status = "paid"
                db.add(inv)
                # Liberate credit
                customer.current_balance -= inv.amount_due
                if customer.current_balance < 0: customer.current_balance = 0
                db.add(customer)
                print(f"      + Recorded payment for Individual Invoice {inv.id}")

    db.commit()
    print("✅ Financial History Seeding Completed Successfully!")

if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_financial_history(db)
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()
