"""Deactivate user accounts (data only, no schema change): they can no longer log in, but orders and history keep their name.

Use it before the site goes public to switch off the demo accounts that the seed script created, or any account that must
not log in any more. It refuses to deactivate the last active admin.

    docker compose exec backend python scripts/deactivate_users.py --dry-run
    docker compose exec backend python scripts/deactivate_users.py                      # the two seed accounts
    docker compose exec backend python scripts/deactivate_users.py a@x.az b@x.az        # chosen accounts
"""
import argparse
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import SessionLocal  # noqa: E402
from app.models.models import User, UserRole  # noqa: E402

SEED_EMAILS = ["admin@company.az", "samir@courier.az"]


def deactivate_users(db: Session, emails: list[str], dry_run: bool = False) -> tuple[list[str], list[str]]:
    """Returns (deactivated e-mails, e-mails not found or already inactive). Raises ValueError if no active admin would remain."""
    targets = db.query(User).filter(User.email.in_(emails)).all()
    active_targets = [u for u in targets if u.is_active]
    remaining_admins = (
        db.query(User)
        .filter(User.role == UserRole.ADMIN, User.is_active.is_(True), User.email.notin_(emails))
        .count()
    )
    if any(u.role == UserRole.ADMIN for u in active_targets) and remaining_admins == 0:
        raise ValueError("Refused: this would leave no active admin. Create one first with create_admin.py.")

    for user in active_targets:
        user.is_active = False
    skipped = sorted(set(emails) - {u.email for u in active_targets})
    if dry_run:
        db.rollback()
    else:
        db.commit()
    return sorted(u.email for u in active_targets), skipped


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("emails", nargs="*", default=SEED_EMAILS, help="accounts to deactivate (default: the seed accounts)")
    ap.add_argument("--dry-run", action="store_true", help="show what would change, write nothing")
    args = ap.parse_args()

    db = SessionLocal()
    try:
        done, skipped = deactivate_users(db, args.emails, dry_run=args.dry_run)
    except ValueError as error:
        sys.exit(str(error))
    finally:
        db.close()

    verb = "Would deactivate" if args.dry_run else "Deactivated"
    print(f"{verb} {len(done)} account(s): {', '.join(done) or '-'}")
    if skipped:
        print(f"Not found or already inactive: {', '.join(skipped)}")


if __name__ == "__main__":
    main()
