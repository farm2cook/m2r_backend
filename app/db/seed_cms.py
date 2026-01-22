from app.db.session import SessionLocal
from app.models.cms import WebPage, BlogPost, Recipe
from app.models.user import User
from app.db import base

def seed_cms():
    db = SessionLocal()
    try:
        # Check if data exists
        if db.query(WebPage).first():
            print("CMS data already exists. Skipping.")
            return

        print("Seeding CMS Web Pages...")
        pages = [
            WebPage(title="About Us", slug="about", content="<h1>About Meat B2B</h1><p>We provide the best meat.</p>", is_published=True),
            WebPage(title="Terms of Service", slug="tos", content="<h1>Terms</h1><p>Rules of the game.</p>", is_published=True)
        ]
        db.add_all(pages)

        print("Seeding CMS Blog Posts...")
        admin = db.query(User).filter(User.email == "admin@b2bmeat.com").first()
        author_id = admin.id if admin else None
        
        posts = [
            BlogPost(title="The Art of Butchery", slug="butchery-art", content="Butchery is an art form...", author_id=author_id, is_published=True),
            BlogPost(title="Wholesale Trends 2026", slug="trends-2026", content="The future of meat is digital.", author_id=author_id, is_published=True)
        ]
        db.add_all(posts)

        print("Seeding CMS Recipes...")
        recipes = [
            Recipe(title="Perfect Ribeye Steak", description="How to cook the best ribeye.", ingredients="Ribeye, Salt, Pepper, Butter", instructions="1. Season. 2. Sear. 3. Rest.", is_active=True),
            Recipe(title="Chicken Bulk Stew", description="Feeding a crowd with chicken.", ingredients="Chicken cases, onions, carrots", instructions="1. Chop. 2. Boil. 3. Serve.", is_active=True)
        ]
        db.add_all(recipes)

        db.commit()
        print("CMS Seeding completed successfully!")
    except Exception as e:
        print(f"Error seeding CMS: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_cms()
