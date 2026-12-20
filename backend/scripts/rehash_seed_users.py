"""Convert legacy SHA-256 password hashes of seed users to bcrypt (data only, no schema change).

The old seed script stored SHA-256 hashes, which login no longer accepts. For every user whose
hash is not bcrypt, this script checks it against the known seed password for that e-mail and,
if it matches, replaces it with a bcrypt hash of the same password. Accounts it cannot convert
are listed; reset them with create_admin.py (admins) or by an admin.

    docker compose exec backend python scripts/rehash_seed_users.py --dry-run
    docker compose exec backend python scripts/rehash_seed_users.py
"""
import argparse
import hashlib
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.security import get_password_hash  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models.models import User  # noqa: E402

# Public demo passwords from scripts/seed_synthetic_data.py (not real credentials).
SEED_PASSWORDS = {
    "admin@company.az": "admin123",
    "samir@courier.az": "courier123",
}


def is_bcrypt(password_hash: str | None) -> bool:
    return bool(password_hash) and password_hash.startswith(("$2a$", "$2b$", "$2y$"))


def rehash_legacy_users(db: Session, dry_run: bool = False) -> tuple[list[str], list[str]]:
    """Returns (converted e-mails, e-mails that still need a password reset)."""
    converted, needs_reset = [], []
    for user in db.query(User).order_by(User.email).all():
        if is_bcrypt(user.password_hash):
            continue
        password = SEED_PASSWORDS.get(user.email)
        if password and user.password_hash == hashlib.sha256(password.encode()).hexdigest():
            if not dry_run:
                user.password_hash = get_password_hash(password)
            converted.append(user.email)
        else:
            needs_reset.append(user.email)
    if dry_run:
        db.rollback()
    else:
        db.commit()
    return converted, needs_reset


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        converted, needs_reset = rehash_legacy_users(db, dry_run=args.dry_run)
    finally:
        db.close()

    verb = "Would convert" if args.dry_run else "Converted"
    print(f"{verb} {len(converted)} user(s) to bcrypt: {', '.join(converted) or '-'}")
    if needs_reset:
        print(f"Cannot convert (unknown password, reset needed): {', '.join(needs_reset)}")


if __name__ == "__main__":
    main()
