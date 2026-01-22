from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app import models

def seed_menus():
    db = SessionLocal()
    try:
        print("🌱 Seeding Navigation Menus...")

        # 1. Clear existing to prevent duplicates during re-seed
        db.query(models.Menu).delete()
        db.flush()

        # --- ADMIN MENUS ---
        admin_dashboard = models.Menu(
            title="Admin Dashboard",
            path="/admin/dashboard",
            icon="DashboardIcon",
            sort_order=1,
            required_permission="admin.view"
        )
        db.add(admin_dashboard)
        
        # Admin Catalog Submenus
        catalog_root = models.Menu(
            title="Catalog Management",
            path="/admin/catalog",
            icon="InventoryIcon",
            sort_order=2,
            required_permission="catalog.manage"
        )
        db.add(catalog_root)
        db.flush()

        db.add_all([
            models.Menu(title="All Products", path="/admin/catalog/products", parent_id=catalog_root.id, sort_order=1),
            models.Menu(title="Attributes & Variations", path="/admin/catalog/variants", parent_id=catalog_root.id, sort_order=2),
            models.Menu(title="Categories", path="/admin/catalog/categories", parent_id=catalog_root.id, sort_order=3),
        ])

        partner_mgmt = models.Menu(
            title="Partner Management",
            path="/admin/partners",
            icon="PeopleIcon",
            sort_order=3,
            required_permission="partners.manage"
        )
        db.add(partner_mgmt)
        db.flush()
        
        db.add_all([
            models.Menu(title="Verification Requests", path="/admin/partners/pending", parent_id=partner_mgmt.id, sort_order=1),
            models.Menu(title="Credit & Limits", path="/admin/partners/financials", parent_id=partner_mgmt.id, sort_order=2),
        ])

        # --- B2B PARTNER MENUS ---
        partner_dashboard = models.Menu(
            title="My Business Dashboard",
            path="/portal/dashboard",
            icon="StoreIcon",
            sort_order=10,
            required_permission="catalog.view" # Available to all verified partners
        )
        db.add(partner_dashboard)

        order_center = models.Menu(
            title="Order Center",
            path="/portal/orders",
            icon="ShoppingCartIcon",
            sort_order=11,
            required_permission="orders.place"
        )
        db.add(order_center)
        db.flush()

        db.add_all([
            models.Menu(title="Place New Order", path="/portal/orders/new", parent_id=order_center.id, sort_order=1),
            models.Menu(title="Order History", path="/portal/orders/history", parent_id=order_center.id, sort_order=2),
            models.Menu(title="Track Shipments", path="/portal/orders/tracking", parent_id=order_center.id, sort_order=3),
        ])

        billing_root = models.Menu(
            title="Finance & Invoices",
            path="/portal/finance",
            icon="ReceiptIcon",
            sort_order=12,
            required_permission="invoices.view"
        )
        db.add(billing_root)

        db.commit()
        print("\n✅ Menu Seeding Completed Successfully!")

    except Exception as e:
        print(f"\n❌ Error seeding menus: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_menus()
