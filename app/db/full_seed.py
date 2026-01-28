
import sys
from pathlib import Path

# Add the root directory to sys.path
sys.path.append(str(Path(__file__).resolve().parents[2]))

from app.db.session import SessionLocal
from app.db.seed_b2b import seed_data as seed_core
from app.db.seed_promotions import seed_promotions
from app.db.seed_membership import seed_membership
from app.db.seed_cms import seed_cms
from app.db.seed_menus import seed_menus
from app.db.seed_financials import seed_financial_history

def run_full_seed():
    print("🚀 STARTING FULL DATABASE SEEDING PIPELINE 🚀")
    db = SessionLocal()
    try:
        # 1. Core Data (Users, Products, Orders, Invoices) - TRUNCATES FIRST
        seed_core(db)
        
        # 2. Specialized Modules
        print("\n--- Seeding Modules ---")
        seed_promotions()
        seed_membership()
        seed_cms()
        seed_menus()
        
        # 3. Financial Realism (Combined Invoices, Payments)
        # Note: seed_financial_history creates its own session or takes one?
        # Let's check seed_financials.py... it takes Session.
        seed_financial_history(db)
        
        print("\n✨ FULL SEEDING COMPLETED SUCCESSFULLY ✨")
    except Exception as e:
        print(f"\nFATAL ERROR DURING FULL SEED: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    run_full_seed()
