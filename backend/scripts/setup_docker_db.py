import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.db.session import engine, SessionLocal
from app.models.models import Base, User, UserRole
from app.core.security import get_password_hash

def setup():
    # 1. Generate all tables in the fresh Docker database
    Base.metadata.create_all(bind=engine)
    
    db = SessionLocal()
    try:
        # 2. Create the admin user if they don't exist
        existing_admin = db.query(User).filter(User.email == "admin@company.az").first()
        if not existing_admin:
            admin = User(
                email="admin@company.az",
                password_hash=get_password_hash("admin123"),
                full_name="System Admin",
                role=UserRole.ADMIN
            )
            db.add(admin)
            db.commit()
            print("Success! Tables created and Admin user seeded in Docker.")
        else:
            print("Admin already exists.")
    finally:
        db.close()

if __name__ == "__main__":
    setup()