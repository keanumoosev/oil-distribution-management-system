import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.db.session import SessionLocal
from app.models.models import User, UserRole
from app.core.security import get_password_hash

def update_credentials():
    db = SessionLocal()
    try:
        # Find the first admin user
        user = db.query(User).filter(User.role == UserRole.ADMIN).first()
        
        if not user:
            print("Admin user not found!")
            return

        # --- CHANGE THESE TO WHATEVER YOU WANT ---
        new_email = "keanumoosev@proton.me"
        new_password = "1102"
        # -----------------------------------------

        user.email = new_email
        user.password_hash = get_password_hash(new_password) # Uses secure bcrypt
        db.commit()
        
        print(f"Success! Admin credentials updated.")
        print(f"Email: {new_email}")
        print(f"Password: {new_password}")
    finally:
        db.close()

if __name__ == "__main__":
    update_credentials()