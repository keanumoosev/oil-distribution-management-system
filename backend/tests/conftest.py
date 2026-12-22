import os
import secrets
import uuid

import pytest

# The app refuses weak SECRET_KEYs at import time; give the test run a random strong one
# unless the caller already set a key.
os.environ.setdefault("SECRET_KEY", secrets.token_urlsafe(48))


@pytest.fixture
def auth_headers(make_user):
    """Factory: auth_headers(UserRole.COURIER) -> Authorization header for a temporary user."""
    return lambda role: make_user(role)[1]


@pytest.fixture
def make_user():
    """Factory: make_user(role) -> (user_id, Authorization header) for a temporary user.

    Users created here are deleted after the test (or deactivated if other rows reference them).
    """
    from app.core.security import create_access_token, get_password_hash
    from app.db.session import SessionLocal
    from app.models.models import User

    db = SessionLocal()
    created = []

    def make(role):
        user = User(
            full_name=f"Test {role.value}",
            email=f"{role.value}-{uuid.uuid4().hex[:8]}@example.com",
            password_hash=get_password_hash("test-pass-123"),
            role=role,
        )
        db.add(user)
        db.commit()
        created.append(user.id)
        return user.id, {"Authorization": f"Bearer {create_access_token(user.id)}"}

    yield make
    db.rollback()
    if created:
        from sqlalchemy.exc import IntegrityError
        from app.models.models import AuditLog
        # Audit rows reference their actor: remove them first (and commit, so a failed user delete keeps this).
        db.query(AuditLog).filter(AuditLog.actor_id.in_(created)).delete(synchronize_session=False)
        db.commit()
        try:
            db.query(User).filter(User.id.in_(created)).delete(synchronize_session=False)
            db.commit()
        except IntegrityError:
            # Something (an order, a stock movement) references the user: keep it, but deactivated.
            db.rollback()
            db.query(User).filter(User.id.in_(created)).update({"is_active": False}, synchronize_session=False)
            db.commit()
    db.close()
