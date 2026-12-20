"""Step 2d/3: products list needs login; customers always have a courier."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Customer, CustomerCourierAssignment, UserRole

client = TestClient(app)


def test_products_list_requires_login():
    assert client.get("/api/v1/products").status_code == 401


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.EMPLOYEE, UserRole.COURIER])
def test_products_list_works_for_every_role(auth_headers, role):
    resp = client.get("/api/v1/products", headers=auth_headers(role))
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def new_customer_payload(**extra):
    return {"name": f"Test Customer {uuid.uuid4().hex[:6]}", "phone": "+994500000000", "address": "Test St 1", **extra}


@pytest.fixture
def cleanup_customers():
    names = []
    yield names
    db = SessionLocal()
    ids = [c.id for c in db.query(Customer).filter(Customer.name.in_(names)).all()]
    if ids:
        db.query(CustomerCourierAssignment).filter(CustomerCourierAssignment.customer_id.in_(ids)).delete(
            synchronize_session=False)
        db.query(Customer).filter(Customer.id.in_(ids)).delete(synchronize_session=False)
        db.commit()
    db.close()


def test_courier_creates_customer_for_himself(make_user, cleanup_customers):
    courier_id, headers = make_user(UserRole.COURIER)
    payload = new_customer_payload()
    cleanup_customers.append(payload["name"])
    resp = client.post("/api/v1/customers", json=payload, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["courier_id"] == str(courier_id)


def test_courier_cannot_create_customer_for_another_courier(make_user, cleanup_customers):
    other_id, _ = make_user(UserRole.COURIER)
    _, headers = make_user(UserRole.COURIER)
    payload = new_customer_payload(courier_id=str(other_id))
    cleanup_customers.append(payload["name"])
    assert client.post("/api/v1/customers", json=payload, headers=headers).status_code == 403


@pytest.mark.parametrize("role", [UserRole.ADMIN, UserRole.EMPLOYEE])
def test_staff_must_name_the_courier(make_user, cleanup_customers, role):
    courier_id, _ = make_user(UserRole.COURIER)
    _, headers = make_user(role)
    payload = new_customer_payload()
    cleanup_customers.append(payload["name"])
    assert client.post("/api/v1/customers", json=payload, headers=headers).status_code == 422

    resp = client.post("/api/v1/customers", json={**payload, "courier_id": str(courier_id)}, headers=headers)
    assert resp.status_code == 200
    assert resp.json()["courier_id"] == str(courier_id)


def test_staff_cannot_assign_customer_to_non_courier(make_user, cleanup_customers):
    employee_id, headers = make_user(UserRole.EMPLOYEE)
    payload = new_customer_payload(courier_id=str(employee_id))
    cleanup_customers.append(payload["name"])
    assert client.post("/api/v1/customers", json=payload, headers=headers).status_code == 400


def test_courier_can_still_list_customers(auth_headers):
    """The courier map page reads /customers; listing stays open to every logged-in role."""
    assert client.get("/api/v1/customers", headers=auth_headers(UserRole.COURIER)).status_code == 200
