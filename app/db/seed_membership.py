from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app import models

def seed_membership():
    db = SessionLocal()
    try:
        print("🌱 Seeding Membership Plans...")
        
        # 1. Define Plans
        plans_data = [
            {
                "name": "Bronze Tier",
                "description": "Basic wholesale access",
                "price": 0,
                "duration_days": 365,
                "benefits": "Standard wholesale pricing, Web portal access"
            },
            {
                "name": "Silver Tier",
                "description": "Priority fulfillment and support",
                "price": 499,
                "duration_days": 365,
                "benefits": "5% Extra discount on bulk, Dedicated account manager, Priority delivery"
            },
            {
                "name": "Gold Tier",
                "description": "Exclusive cuts and maximum savings",
                "price": 999,
                "duration_days": 365,
                "benefits": "10% Extra discount on bulk, Early access to seasonal cuts, Free logistics"
            }
        ]
        
        seeded_plans = []
        for p_data in plans_data:
            # Check if exists
            existing = db.query(models.MembershipPlan).filter(models.MembershipPlan.name == p_data["name"]).first()
            if not existing:
                plan = models.MembershipPlan(**p_data)
                db.add(plan)
                seeded_plans.append(plan)
                print(f"   + Added {p_data['name']}")
            else:
                seeded_plans.append(existing)
                print(f"   ~ {p_data['name']} already exists")
        
        db.flush()
        
        print("\n🌱 Assigning Memberships to Test Customers...")
        
        # Get a test customer (e.g., the first one verified or any)
        customer = db.query(models.Customer).first()
        if customer:
            # Check if customer already has a membership
            existing_membership = db.query(models.Membership).filter(models.Membership.customer_id == customer.id).first()
            if not existing_membership:
                # Assign Gold Tier to our first customer for testing
                gold_plan = seeded_plans[-1]
                membership = models.Membership(
                    customer_id=customer.id,
                    plan_id=gold_plan.id,
                    start_date=datetime.utcnow().date(),
                    end_date=(datetime.utcnow() + timedelta(days=gold_plan.duration_days)).date(),
                    is_active=True
                )
                db.add(membership)
                print(f"   + Assigned Gold Tier to {customer.business_name or customer.name}")
            else:
                print(f"   ~ {customer.business_name or customer.name} already has a membership")
        else:
            print("   ! No customers found to assign memberships.")

        db.commit()
        print("\n✅ Membership Seeding Completed Successfully!")

    except Exception as e:
        print(f"\n❌ Error seeding membership: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_membership()
