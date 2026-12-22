"""Admin audit log: access control, customer changes, failed logins and rejected write requests."""
import json
import uuid

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.models import UserRole

client = TestClient(app)
API = "/api/v1"


@pytest.fixture(scope="module")
def admin():
    resp = client.post(f"{API}/auth/login", data={"username": "admin@company.az", "password": "admin123"})
    assert resp.status_code == 200, "Seeded admin missing (run seed_synthetic_data.py on oil_logistics_test)"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def audit(admin, **params):
    resp = client.get(f"{API}/audit-log", headers=admin, params=params)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_only_admin_can_read(make_user):
    assert client.get(f"{API}/audit-log").status_code == 401
    for role in (UserRole.EMPLOYEE, UserRole.COURIER):
        _, headers = make_user(role)
        assert client.get(f"{API}/audit-log", headers=headers).status_code == 403


def test_admin_read_shape_and_limit(admin):
    page = audit(admin, limit=5)
    assert set(page) == {"total", "items"}
    assert len(page["items"]) <= 5
    dates = [i["created_at"] for i in page["items"]]
    assert dates == sorted(dates, reverse=True)
    assert client.get(f"{API}/audit-log", headers=admin, params={"limit": 201}).status_code == 422


def test_customer_create_update_delete_are_logged(admin, make_user):
    courier_id, _ = make_user(UserRole.COURIER)
    name = f"Audit Customer {uuid.uuid4().hex[:6]}"
    resp = client.post(f"{API}/customers", headers=admin, json={
        "name": name, "phone": "+994500000001", "address": "Old Street 1", "courier_id": str(courier_id)})
    assert resp.status_code == 200, resp.text
    cid = resp.json()["id"]

    assert client.put(f"{API}/customers/{cid}", headers=admin,
                      json={"phone": "+994500000002", "address": "New Street 2"}).status_code == 200
    assert client.delete(f"{API}/customers/{cid}", headers=admin).status_code == 204

    rows = audit(admin, entity_type="customer", search=cid)["items"]
    by_action = {r["action"]: r for r in rows}
    assert {"customer_created", "customer_updated", "customer_deleted"} <= set(by_action)

    changes = by_action["customer_updated"]["details"]
    assert changes["phone"] == {"old": "+994500000001", "new": "+994500000002"}
    assert changes["address"] == {"old": "Old Street 1", "new": "New Street 2"}
    assert "name" not in changes  # unchanged fields are not listed
    assert by_action["customer_created"]["details"]["name"] == name
    assert by_action["customer_deleted"]["details"]["address"] == "New Street 2"
    assert by_action["customer_updated"]["actor_email"] == "admin@company.az"
    assert by_action["customer_updated"]["method"] == "PUT"
    assert by_action["customer_updated"]["path"] == f"{API}/customers/{cid}"


def test_failed_login_is_logged_without_password(admin):
    email = f"nobody-{uuid.uuid4().hex[:8]}@example.com"
    password = f"Secret-{uuid.uuid4().hex}"
    assert client.post(f"{API}/auth/login", data={"username": email, "password": password}).status_code == 401

    page = audit(admin, action="login_failed", search=email)
    assert page["total"] == 1
    row = page["items"][0]
    assert row["actor_email"] == email and row["actor_id"] is None
    # the password must not appear in any audit row
    everything = json.dumps(audit(admin, limit=200)["items"])
    assert password not in everything


def test_successful_login_is_logged(admin):
    rows = audit(admin, action="login", search="admin@company.az")
    assert rows["total"] >= 1


def test_rejected_write_request_is_logged(admin, make_user):
    fake_id = uuid.uuid4()
    assert client.delete(f"{API}/customers/{fake_id}", headers=admin).status_code == 404
    row = audit(admin, action="request_rejected", search=str(fake_id))["items"][0]
    assert row["entity_type"] == "request"
    assert row["status_code"] == 404
    assert row["method"] == "DELETE"
    assert row["actor_email"] == "admin@company.az"

    # a forbidden write by an employee is logged with the employee as actor
    emp_id, emp = make_user(UserRole.EMPLOYEE)
    other = uuid.uuid4()
    assert client.delete(f"{API}/customers/{other}", headers=emp).status_code == 403
    row = audit(admin, action="request_rejected", search=str(other))["items"][0]
    assert row["status_code"] == 403 and row["actor_id"] == str(emp_id)


def test_reads_and_login_are_not_logged_as_rejected(admin):
    client.get(f"{API}/customers")  # 401 on a GET: not a write
    client.post(f"{API}/auth/login", data={"username": "x@example.com", "password": "y"})
    assert audit(admin, action="request_rejected", search="/auth/login")["total"] == 0
