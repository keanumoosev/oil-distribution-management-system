"""Create (or reset) an admin user from environment variables / arguments.

    docker compose exec backend python scripts/create_admin.py \
        --email you@company.az --password 'a-strong-password' --name 'Your Name'
"""
import argparse
import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from app.core.security import get_password_hash  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.models import User, UserRole  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default=os.environ.get("ADMIN_EMAIL"))
    ap.add_argument("--password", default=os.environ.get("ADMIN_PASSWORD"))
    ap.add_argument("--name", default=os.environ.get("ADMIN_NAME", "Administrator"))
    ap.add_argument("--role", default=os.environ.get("ADMIN_ROLE", "admin"), choices=["admin", "employee"],
                    help="admin (default) or employee, for example the Telegram bot's service account")
    a = ap.parse_args()
    if not a.email or not a.password:
        sys.exit("Provide --email and --password (or ADMIN_EMAIL / ADMIN_PASSWORD).")
    if len(a.password) < 8:
        sys.exit("Password must be at least 8 characters.")

    role = UserRole(a.role)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == a.email).first()
        if user:
            user.password_hash = get_password_hash(a.password)
            user.role, user.is_active = role, True
            action = "updated"
        else:
            db.add(User(full_name=a.name, email=a.email, role=role,
                        password_hash=get_password_hash(a.password)))
            action = "created"
        db.commit()
        print(f"{a.role.capitalize()} {a.email} {action}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
