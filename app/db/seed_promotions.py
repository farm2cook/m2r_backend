from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app import models

def seed_promotions():
    db = SessionLocal()
    try:
        print("🌱 Seeding Promotional Campaigns...")

        # 1. Define Promotions
        promotions_data = [
            {
                "name": "B2B Launch Discount",
                "code": "LAUNCH10",
                "description": "10% off for the first month of partner launch.",
                "discount_type": "percentage",
                "discount_value": 10.0,
                "start_date": datetime.utcnow(),
                "end_date": datetime.utcnow() + timedelta(days=30),
                "is_active": True,
                "usage_limit": 100
            },
            {
                "name": "New Year Special",
                "code": "NEWYEAR24",
                "description": "Fixed $50 discount for bulk orders over $500.",
                "discount_type": "fixed",
                "discount_value": 50.0,
                "start_date": datetime(2024, 1, 1),
                "end_date": datetime(2024, 1, 15),
                "is_active": True,
                "usage_limit": 50
            },
            {
                "name": "Summer BBQ Bash",
                "code": "BBQ15",
                "description": "15% off on all Grilling/BBQ category cuts.",
                "discount_type": "percentage",
                "discount_value": 15.0,
                "start_date": datetime(2024, 6, 1),
                "end_date": datetime(2024, 8, 31),
                "is_active": False, # Scheduled for future
                "usage_limit": None
            }
        ]

        for p_data in promotions_data:
            existing = db.query(models.Promotion).filter(models.Promotion.code == p_data["code"]).first()
            if not existing:
                promo = models.Promotion(**p_data)
                db.add(promo)
                print(f"   + Added Promotion: {p_data['name']} (Code: {p_data['code']})")
            else:
                print(f"   ~ Promotion {p_data['code']} already exists")

        db.commit()
        print("\n✅ Promotion Seeding Completed Successfully!")

    except Exception as e:
        print(f"\n❌ Error seeding promotions: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_promotions()
