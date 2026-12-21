import os
import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.db.session import engine, SessionLocal
from app.models.models import Base, User, UserRole
from app.core.security import get_password_hash

def setup():
    # The admin login comes from the environment: no password is stored in the code.
    email = os.environ.get("ADMIN_EMAIL")
    password = os.environ.get("ADMIN_PASSWORD")
    if not email or not password or len(password) < 8:
        sys.exit("Set ADMIN_EMAIL and ADMIN_PASSWORD (at least 8 characters). Prefer create_admin.py after `alembic upgrade head`.")

    # 1. Generate all tables in the fresh Docker database
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # 2. Create the admin user if they don't exist
        existing_admin = db.query(User).filter(User.email == email).first()
        if not existing_admin:
            admin = User(
                email=email,
                password_hash=get_password_hash(password),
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
