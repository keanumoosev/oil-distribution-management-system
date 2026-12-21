"""Customers: add, view, change and delete (course requirement), with the permission rules."""
import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Inventory, UserRole

client = TestClient(app)
API = "/api/v1"


@pytest.fixture(scope="module")
def admin():
    resp = client.post(f"{API}/auth/login", data={"username": "admin@company.az", "password": "admin123"})
    assert resp.status_code == 200, "Seeded admin missing (run seed_synthetic_data.py on oil_logistics_test)"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def stock():
    db = SessionLocal()
    try:
        inv = db.query(Inventory).filter(Inventory.physical_quantity - Inventory.reserved_quantity >= 5).first()
        assert inv, "Seeded inventory missing"
        return {"location_id": str(inv.location_id), "product_id": str(inv.product_id)}
    finally:
        db.close()


@pytest.fixture
def courier_a(make_user):
    return make_user(UserRole.COURIER)


@pytest.fixture
def courier_b(make_user):
    return make_user(UserRole.COURIER)


def new_customer(headers, courier_id=None, name="CRUD Test Customer"):
    body = {"name": name, "phone": "+994500000000", "address": "Baku, Test street 1"}
    if courier_id:
        body["courier_id"] = courier_id
    resp = client.post(f"{API}/customers", json=body, headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_courier_full_cycle_add_view_change_delete(courier_a):
    cid, headers = courier_a
    created = new_customer(headers)
    assert created["courier_id"] == str(cid)

    # view
    ids = [c["id"] for c in client.get(f"{API}/customers", headers=headers).json()]
    assert created["id"] in ids

    # change (partial update)
    resp = client.put(f"{API}/customers/{created['id']}", json={"name": "  Renamed  ", "phone": "+994511111111"}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["name"] == "Renamed"  # whitespace trimmed
    assert resp.json()["phone"] == "+994511111111"
    assert resp.json()["address"] == "Baku, Test street 1"  # untouched

    # delete
    assert client.delete(f"{API}/customers/{created['id']}", headers=headers).status_code == 204
    ids = [c["id"] for c in client.get(f"{API}/customers", headers=headers).json()]
    assert created["id"] not in ids
    assert client.delete(f"{API}/customers/{created['id']}", headers=headers).status_code == 404


def test_update_validation(courier_a):
    _, headers = courier_a
    cust = new_customer(headers)
    url = f"{API}/customers/{cust['id']}"
    assert client.put(url, json={}, headers=headers).status_code == 422
    assert client.put(url, json={"name": "   "}, headers=headers).status_code == 422
    assert client.put(url, json={"name": None}, headers=headers).status_code == 422
    assert client.put(url, json={"latitude": 123}, headers=headers).status_code == 422
    client.delete(url, headers=headers)


def test_other_courier_cannot_touch_my_customer(courier_a, courier_b):
    _, headers_a = courier_a
    _, headers_b = courier_b
    cust = new_customer(headers_a)
    url = f"{API}/customers/{cust['id']}"
    assert client.put(url, json={"name": "Hijack"}, headers=headers_b).status_code == 404
    assert client.delete(url, headers=headers_b).status_code == 404
    assert client.get(f"{API}/customers", headers=headers_b).json() == []
    client.delete(url, headers=headers_a)


def test_employee_can_edit_but_not_delete(courier_a, make_user, admin):
    cid, headers = courier_a
    _, emp = make_user(UserRole.EMPLOYEE)
    cust = new_customer(headers)
    url = f"{API}/customers/{cust['id']}"
    assert client.put(url, json={"address": "New address"}, headers=emp).status_code == 200
    assert client.delete(url, headers=emp).status_code == 403
    assert client.delete(url, headers=admin).status_code == 204


def test_cannot_delete_customer_with_orders(admin, courier_a, stock):
    cid, headers = courier_a
    cust = new_customer(headers)
    order = client.post(f"{API}/orders", headers=headers, json={
        "customer_id": cust["id"], "source_location_id": stock["location_id"],
        "items": [{"product_id": stock["product_id"], "quantity": 1}]})
    assert order.status_code == 200, order.text

    resp = client.delete(f"{API}/customers/{cust['id']}", headers=headers)
    assert resp.status_code == 409
    assert "1 order" in resp.json()["detail"]
    assert client.delete(f"{API}/customers/{cust['id']}", headers=admin).status_code == 409

    # clean up the open reservation so the shared test data stays tidy
    client.post(f"{API}/orders/{order.json()['id']}/cancel", headers=headers)


def test_requires_login():
    fake = "00000000-0000-0000-0000-000000000000"
    assert client.put(f"{API}/customers/{fake}", json={"name": "x"}).status_code == 401
    assert client.delete(f"{API}/customers/{fake}").status_code == 401
