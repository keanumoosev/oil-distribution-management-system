"""Step 2b: only bcrypt hashes log in; legacy SHA-256 seed hashes are converted by a script."""
import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient

from app.core.security import get_password_hash, verify_password
from app.db.session import SessionLocal
from app.main import app
from app.models.models import User, UserRole
from scripts import rehash_seed_users

client = TestClient(app)
PASSWORD = "legacy-pass-123"


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.fixture
def legacy_user():
    """A temporary courier whose password is stored as a legacy SHA-256 hash."""
    db = SessionLocal()
    user = User(
        full_name="Legacy Hash Test",
        email=f"legacy-{uuid.uuid4().hex[:8]}@example.com",
        password_hash=sha256(PASSWORD),
        role=UserRole.COURIER,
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


def login(email: str, password: str):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def test_verify_password_accepts_only_bcrypt():
    assert verify_password(PASSWORD, get_password_hash(PASSWORD))
    assert not verify_password("wrong", get_password_hash(PASSWORD))
    assert not verify_password(PASSWORD, sha256(PASSWORD))
    assert not verify_password(PASSWORD, "")
    assert not verify_password(PASSWORD, None)


def test_sha256_hash_cannot_log_in(legacy_user):
    resp = login(legacy_user.email, PASSWORD)
    assert resp.status_code == 401
    assert resp.headers.get("www-authenticate") == "Bearer"


def test_unknown_email_returns_401():
    assert login("nobody@example.com", PASSWORD).status_code == 401


def test_rehash_dry_run_changes_nothing(legacy_user, monkeypatch):
    monkeypatch.setitem(rehash_seed_users.SEED_PASSWORDS, legacy_user.email, PASSWORD)
    db = SessionLocal()
    try:
        converted, _ = rehash_seed_users.rehash_legacy_users(db, dry_run=True)
    finally:
        db.close()
    assert legacy_user.email in converted
    assert login(legacy_user.email, PASSWORD).status_code == 401


def test_rehash_converts_seed_user_and_login_works(legacy_user, monkeypatch):
    monkeypatch.setitem(rehash_seed_users.SEED_PASSWORDS, legacy_user.email, PASSWORD)
    db = SessionLocal()
    try:
        converted, _ = rehash_seed_users.rehash_legacy_users(db)
        stored = db.query(User).filter(User.id == legacy_user.id).one().password_hash
    finally:
        db.close()
    assert legacy_user.email in converted
    assert stored.startswith("$2")
    assert login(legacy_user.email, PASSWORD).status_code == 200


def test_rehash_reports_unknown_password(legacy_user):
    db = SessionLocal()
    try:
        converted, needs_reset = rehash_seed_users.rehash_legacy_users(db, dry_run=True)
    finally:
        db.close()
    assert legacy_user.email in needs_reset
    assert legacy_user.email not in converted
