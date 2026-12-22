"""Step 2c: strong SECRET_KEY required; every token failure answers 401 + WWW-Authenticate."""
import uuid
from datetime import timedelta

import pytest
from jose import jwt
from pydantic import ValidationError
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.core.security import ALGORITHM, create_access_token, get_password_hash
from app.db.session import SessionLocal
from app.main import app
from app.models.models import User, UserRole

client = TestClient(app)
STRONG_KEY = "x" * 40


# --- SECRET_KEY check -------------------------------------------------------

@pytest.mark.parametrize("key", ["super-secret-development-key", "change-me-long-random-string", "", "short-key"])
def test_weak_secret_key_is_refused(key):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        Settings(SECRET_KEY=key, ALLOW_INSECURE_DEV_SECRET=False)


def test_weak_secret_key_allowed_with_dev_flag():
    assert Settings(SECRET_KEY="short-key", ALLOW_INSECURE_DEV_SECRET=True).SECRET_KEY == "short-key"


def test_strong_secret_key_is_accepted():
    assert Settings(SECRET_KEY=STRONG_KEY, ALLOW_INSECURE_DEV_SECRET=False).SECRET_KEY == STRONG_KEY


# --- token failures -> 401 --------------------------------------------------

@pytest.fixture
def temp_user():
    db = SessionLocal()
    user = User(
        full_name="Token Test",
        email=f"token-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=get_password_hash("token-pass-123"),
        role=UserRole.EMPLOYEE,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    yield user
    from app.models.models import AuditLog
    db.query(AuditLog).filter(AuditLog.actor_id == user.id).delete()
    db.query(User).filter(User.id == user.id).delete()
    db.commit()
    db.close()


def me(token: str):
    return client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})


def assert_401(resp):
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "Bearer"


def test_valid_token_works(temp_user):
    assert me(create_access_token(temp_user.id)).status_code == 200


def test_garbage_token_returns_401():
    assert_401(me("not-a-jwt"))


def test_token_signed_with_other_key_returns_401(temp_user):
    forged = jwt.encode({"sub": str(temp_user.id)}, "some-other-key-" + "y" * 32, algorithm=ALGORITHM)
    assert_401(me(forged))


def test_expired_token_returns_401(temp_user):
    assert_401(me(create_access_token(temp_user.id, expires_delta=timedelta(minutes=-1))))


@pytest.mark.parametrize("payload", [{}, {"sub": "not-a-uuid"}, {"sub": str(uuid.uuid4())}])
def test_bad_or_unknown_subject_returns_401(payload):
    """Missing subject, malformed subject, and a user that does not exist."""
    assert_401(me(jwt.encode(payload, settings.SECRET_KEY, algorithm=ALGORITHM)))


def test_inactive_user_returns_401(temp_user):
    db = SessionLocal()
    db.query(User).filter(User.id == temp_user.id).update({"is_active": False})
    db.commit()
    db.close()
    assert_401(me(create_access_token(temp_user.id)))
