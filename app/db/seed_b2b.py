import sys
from pathlib import Path

# Add the parent directory to sys.path to allow importing from 'app'
sys.path.append(str(Path(__file__).resolve().parents[2]))

from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.db import base
from app.core.security import get_password_hash
from app.models.order import OrderStatus
from datetime import datetime, timedelta
import random

def seed_data(db: Session):
    try:
        print("Clearing existing data using TRUNCATE CASCADE...")
        from sqlalchemy import text
        # List only the main tables; CASCADE will handle the rest
        main_tables = [
            "users", "customers", "products", "categories", 
            "configurations", "shipping_methods", "delivery_zones", 
            "tax_templates"
        ]
        
        for table in main_tables:
            try:
                print(f"  Truncating {table}...")
                db.execute(text(f"TRUNCATE TABLE {table} RESTART IDENTITY CASCADE"))
            except Exception as e:
                print(f"  Warning: Could not truncate {table}: {e}")
        
        db.commit()
    except Exception as e:
        print(f"Error during clearing: {e}")
        db.rollback()
        raise

    try:
        print("Seeding B2B Users...")
        admin_user = base.User(
            email="admin@b2bmeat.com",
            hashed_password=get_password_hash("password123"),
            full_name="B2B Portal Admin",
            is_superuser=True,
            role="staff"
        )
        db.add(admin_user)
        db.commit() # Commit users immediately
        print(f"  Admin user created: {admin_user.email}")
    except Exception as e:
        print(f"Error seeding users: {e}")
        db.rollback()

    print("Seeding Categories...")
    categories = [
        base.Category(name="Bulk Poultry", description="Wholesale chicken and turkey products"),
        base.Category(name="Beef Primal Cuts", description="Large beef cuts for butchers and restaurants"),
        base.Category(name="Lamb & Mutton", description="Horeca grade lamb portions"),
        base.Category(name="Seafood Wholesale", description="Bulk frozen and fresh seafood")
    ]
    for cat in categories:
        db.add(cat)
    db.commit()
    print(f"  Categories seeded: {len(categories)}")

    print("Seeding Partners...")
    today = datetime.utcnow().date()
    partners = [
        base.Customer(
            name="Global Distribution Corp",
            business_name="Global Food Dist Ltd",
            email="procurement@globaldist.com",
            hashed_password=get_password_hash("password123"),
            phone="+15550101",
            address="123 Logistics Way, Port City",
            customer_type="b2b",
            tax_id="TAX-9988-77",
            credit_limit=50000.0,
            is_verified=True,
            status="verified",
            is_active=True,
            billing_cycle="weekly",
            created_at=today - timedelta(days=60) # Active
        ),
        base.Customer(
            name="The Steakhouse Group",
            business_name="Premium Dining LLC",
            email="chef@steakhouse.com",
            hashed_password=get_password_hash("password123"),
            phone="+15550202",
            address="45 Gourmet Blvd, Midtown",
            customer_type="b2b",
            tax_id="BN-4455-66",
            credit_limit=15000.0,
            is_verified=True,
            status="verified",
            is_active=True,
            billing_cycle="10_days",
            created_at=today - timedelta(days=120) # Loyal
        ),
        base.Customer(
            name="Risky Business BBQ",
            business_name="Risky BBQ Inc",
            email="manager@riskybbq.com",
            hashed_password=get_password_hash("password123"),
            phone="+15550999",
            address="99 High Risk Rd",
            customer_type="b2b",
            tax_id="RSK-0000-00",
            credit_limit=1000.0,
            current_balance=950.0, # 95% usage!
            is_verified=True,
            status="verified",
            is_active=True,
            billing_cycle="monthly",
            created_at=today - timedelta(days=45)
        ),
        base.Customer(
            name="Churned Burger Joint",
            business_name="Old Burgers LLC",
            email="owner@oldburgers.com",
            hashed_password=get_password_hash("password123"),
            phone="+15550404",
            address="Old Town Road",
            customer_type="b2b",
            tax_id="OLD-1234",
            credit_limit=5000.0,
            is_verified=True,
            status="verified",
            is_active=True,
            created_at=today - timedelta(days=200) # Churned logic test
        ),
        base.Customer(
            name="Fresh Mart Retail",
            business_name="Fresh Mart Supermarkets",
            email="buyers@freshmart.com",
            hashed_password=get_password_hash("password123"),
            phone="+15550303",
            address="Supermarket complex, Suburbia",
            customer_type="b2b",
            tax_id="RE-1122-33",
            credit_limit=25000.0,
            is_verified=False,
            status="submitted",
            is_active=True,
            created_at=today # New
        )
    ]
    for p in partners:
        db.add(p)
    db.commit()
    print(f"  Partners seeded: {len(partners)}")
    
    # Seeding Locations for Geographic Analytics
    print("Seeding Locations...")
    locations = [
        base.Location(name="HQ Warehouse", address="123 Logistics Way", city="New York", state="NY", zip_code="10001", customer_id=partners[0].id),
        base.Location(name="Midtown Kitchen", address="45 Gourmet Blvd", city="Chicago", state="IL", zip_code="60601", customer_id=partners[1].id),
        base.Location(name="BBQ Pit", address="99 High Risk Rd", city="Austin", state="TX", zip_code="73301", customer_id=partners[2].id),
        base.Location(name="Old Joint", address="Old Town Road", city="Seattle", state="WA", zip_code="98101", customer_id=partners[3].id),
    ]
    for loc in locations:
        db.add(loc)
    db.commit()
    print(f"  Locations seeded: {len(locations)}")

    print("Seeding Products...")
    products = [
        base.Product(
            name="Whole Chicken Bulk Pack",
            sku="CHK-BLK-001",
            price=45.00,
            wholesale_price=38.50,
            unit="Case (10 units)",
            min_order_quantity=5,
            stock_quantity=500, # Healthy
            category_id=categories[0].id,
            is_active=True
        ),
        base.Product(
            name="Ribeye Steak Primal Cut",
            sku="BF-RBY-002",
            price=250.00,
            wholesale_price=215.00,
            unit="10lb Primal",
            min_order_quantity=2,
            stock_quantity=120, # Healthy
            category_id=categories[1].id,
            is_active=True
        ),
        base.Product(
            name="Lamb Rack French Trimmed",
            sku="LMB-FRN-003",
            price=120.00,
            wholesale_price=95.00,
            unit="5lb Pack",
            min_order_quantity=10,
            stock_quantity=14, # Low (1.4x MOQ)
            category_id=categories[2].id,
            is_active=True
        ),
        base.Product(
            name="Frozen Salmon Fillets",
            sku="SEA-SLM-004",
            price=180.00,
            wholesale_price=160.00,
            unit="20lb Master Carton",
            min_order_quantity=5,
            stock_quantity=3, # Critical (< MOQ)
            category_id=categories[3].id,
            is_active=True
        )
    ]
    for prod in products:
        db.add(prod)
    db.commit()
    print(f"  Products seeded: {len(products)}")

    print("Seeding Contract Pricing...")
    special_price = base.PartnerPrice(
        partner_id=partners[1].id,
        product_id=products[1].id,
        custom_price=195.00
    )
    db.add(special_price)
    db.commit()

    print("Seeding Orders...")
    
    # Active orders for recent trends
    for i in range(15):
        # Weighted random choice to simulate meaningful data
        partner = random.choice(partners[:3]) # Only active/risky/loyal place orders
        loc = next((l for l in locations if l.customer_id == partner.id), None)
        
        created_date = datetime.utcnow() - timedelta(days=random.randint(0, 45))
        
        status = random.choice([
            OrderStatus.PENDING, 
            OrderStatus.CONFIRMED, 
            OrderStatus.PACKED,
            OrderStatus.OUT_FOR_DELIVERY, 
            OrderStatus.DELIVERED
        ])
        
        updated_date = created_date
        if status == OrderStatus.DELIVERED:
            updated_date = created_date + timedelta(hours=random.randint(4, 72)) # Fulfillment time data
        
        order = base.Order(
            customer_id=partner.id,
            total_amount=0, # Calc below
            status=status,
            created_at=created_date,
            updated_at=updated_date,
            payment_terms="Net 30",
            po_number=f"PO-{random.randint(10000, 99999)}",
            location_id=loc.id if loc else None,
            notes="Seeded Order"
        )
        db.add(order)
        db.flush()
        
        total = 0
        for _ in range(random.randint(1, 4)):
            prod = random.choice(products)
            qty = random.randint(2, 10)
            price = prod.wholesale_price
            
            item_total = price * qty
            total += item_total
            
            item = base.OrderItem(
                order_id=order.id,
                product_id=prod.id,
                quantity=qty,
                unit_price=price,
                total_price=item_total
            )
            db.add(item)
            
        order.total_amount = total
        db.commit() # Commit after each order
    
    # Old orders for Churned customer
    churned_partner = partners[3]
    loc = next((l for l in locations if l.customer_id == churned_partner.id), None)
    for i in range(3):
        order = base.Order(
            customer_id=churned_partner.id,
            total_amount=random.uniform(500, 2000),
            status=OrderStatus.DELIVERED,
            created_at=datetime.utcnow() - timedelta(days=random.randint(100, 150)), # > 90 days ago
            updated_at=datetime.utcnow() - timedelta(days=random.randint(95, 145)),
            location_id=loc.id if loc else None
        )
        db.add(order)
        db.commit() # Commit after each order
        
    db.commit()

    print("Seeding Invoices...")
    from app.services.invoice import invoice_service
    all_orders = db.query(base.Order).all()
    for order in all_orders:
        # Create an invoice for each order
        invoice = base.Invoice(
            customer_id=order.customer_id,
            order_id=order.id,
            amount_due=order.total_amount,
            due_date=order.created_at + timedelta(days=30), # Net 30
            status="sent",
            created_at=order.created_at
        )
        db.add(invoice)
        db.flush()
        
        # Generate PDF
        customer = db.query(base.Customer).filter(base.Customer.id == order.customer_id).first()
        items = db.query(base.OrderItem).filter(base.OrderItem.order_id == order.id).all()
        
        try:
            pdf_url = invoice_service.generate_pdf(invoice, customer, items)
            invoice.pdf_url = pdf_url
            db.commit() # Commit after each invoice with its PDF
        except Exception as e:
            print(f"  Warning: Failed to generate PDF for invoice {invoice.id}: {e}")
            db.rollback()
            
    db.commit()
    print(f"  Invoices seeded and PDFs generated: {len(all_orders)}")

    try:
        print("Seeding Settings...")
        configs = [
            base.Configuration(key="SITE_NAME", value="B2B Meat Platform", description="Platform Public Name"),
            base.Configuration(key="SUPPORT_EMAIL", value="support@b2bmeat.com", description="Customer Support Contact"),
            base.Configuration(key="MIN_ORDER_VAL", value="500", description="Minimum order value in USD"),
            base.Configuration(key="MAX_CREDIT_DEFAULT", value="5000", description="Default credit limit for new partners")
        ]
        for c in configs:
            db.add(c)
        
        shipping_methods = [
            base.ShippingMethod(name="Standard Delivery", price=25.0, estimated_days=3, description="Refrigerated truck delivery"),
            base.ShippingMethod(name="Express Cooling", price=75.0, estimated_days=1, description="Priority frozen dispatch"),
            base.ShippingMethod(name="Pickup", price=0.0, estimated_days=0, description="Pickup from warehouse")
        ]
        for s in shipping_methods:
            db.add(s)

        zones = [
            base.DeliveryZone(name="Downtown Metro", zip_codes="10001,10002,10003", fee=10.0),
            base.DeliveryZone(name="Suburbs", zip_codes="20001,20005,20010", fee=35.0),
            base.DeliveryZone(name="Regional", zip_codes="30000,40000", fee=150.0)
        ]
        for z in zones:
            db.add(z)
        
        db.commit()
    except Exception as e:
        print(f"Error seeding settings: {e}")
        db.rollback()

    print("Seeding completed successfully!")

if __name__ == "__main__":
    db = SessionLocal()
    try:
        seed_data(db)
    except Exception as e:
        import traceback
        traceback.print_exc()
    finally:
        db.close()
