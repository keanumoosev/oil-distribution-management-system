"""Deactivating accounts: scripts/deactivate_users.py and the login check."""
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import User, UserRole
from scripts.deactivate_users import deactivate_users

client = TestClient(app)


def login(email, password="test-pass-123"):
    return client.post("/api/v1/auth/login", data={"username": email, "password": password})


def email_of(user_id):
    db = SessionLocal()
    try:
        return db.get(User, user_id).email
    finally:
        db.close()


def test_deactivated_account_cannot_log_in(make_user):
    user_id, _ = make_user(UserRole.EMPLOYEE)
    email = email_of(user_id)
    assert login(email).status_code == 200

    db = SessionLocal()
    try:
        done, skipped = deactivate_users(db, [email])
    finally:
        db.close()
    assert done == [email] and skipped == []
    resp = login(email)
    assert resp.status_code == 401 and resp.json()["detail"] == "Incorrect email or password"


def test_dry_run_changes_nothing(make_user):
    user_id, _ = make_user(UserRole.COURIER)
    email = email_of(user_id)
    db = SessionLocal()
    try:
        done, _ = deactivate_users(db, [email], dry_run=True)
    finally:
        db.close()
    assert done == [email]
    assert login(email).status_code == 200


def test_unknown_and_already_inactive_are_reported(make_user):
    user_id, _ = make_user(UserRole.COURIER)
    email = email_of(user_id)
    db = SessionLocal()
    try:
        deactivate_users(db, [email])
        done, skipped = deactivate_users(db, [email, "nobody@example.com"])
    finally:
        db.close()
    assert done == []
    assert skipped == sorted([email, "nobody@example.com"])


def test_last_active_admin_cannot_be_deactivated():
    db = SessionLocal()
    try:
        admins = [u.email for u in db.query(User).filter(User.role == UserRole.ADMIN, User.is_active.is_(True)).all()]
        assert admins, "Seeded admin missing"
        with pytest.raises(ValueError):
            deactivate_users(db, admins, dry_run=True)
        # nothing was changed
        assert db.query(User).filter(User.email.in_(admins), User.is_active.is_(True)).count() == len(admins)
    finally:
        db.close()
