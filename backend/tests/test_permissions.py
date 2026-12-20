"""Step 2d: products list needs login; only admin/employee can create customers."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Customer, UserRole

client = TestClient(app)


def test_products_list_requires_login():
    assert client.get("/api/v1/products").status_code == 401


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.EMPLOYEE, UserRole.COURIER])
def test_products_list_works_for_every_role(auth_headers, role):
    resp = client.get("/api/v1/products", headers=auth_headers(role))
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def new_customer_payload():
    return {"name": f"Test Customer {uuid.uuid4().hex[:6]}", "phone": "+994500000000", "address": "Test St 1"}


@pytest.fixture
def cleanup_customers():
    names = []
    yield names
    db = SessionLocal()
    db.query(Customer).filter(Customer.name.in_(names)).delete(synchronize_session=False)
    db.commit()
    db.close()


def test_courier_cannot_create_customer(auth_headers, cleanup_customers):
    payload = new_customer_payload()
    cleanup_customers.append(payload["name"])
    resp = client.post("/api/v1/customers", json=payload, headers=auth_headers(UserRole.COURIER))
    assert resp.status_code == 403


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.EMPLOYEE])
def test_admin_and_employee_can_create_customer(auth_headers, cleanup_customers, role):
    payload = new_customer_payload()
    cleanup_customers.append(payload["name"])
    resp = client.post("/api/v1/customers", json=payload, headers=auth_headers(role))
    assert resp.status_code == 200
    assert resp.json()["name"] == payload["name"]


def test_courier_can_still_list_customers(auth_headers):
    """The courier map page reads /customers; listing stays open to every logged-in role."""
    assert client.get("/api/v1/customers", headers=auth_headers(UserRole.COURIER)).status_code == 200
