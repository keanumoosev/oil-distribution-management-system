"""Step 2e: order create validation (no partial orders) and POST /orders/{id}/cancel."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Customer, Inventory, Order, UserRole

client = TestClient(app)


@pytest.fixture
def stock():
    """IDs of a customer and an inventory row (location + product) with enough available stock."""
    db = SessionLocal()
    try:
        inv = db.query(Inventory).filter(
            Inventory.physical_quantity - Inventory.reserved_quantity >= 5
        ).first()
        customer = db.query(Customer).first()
        assert inv and customer, "Seeded test data is missing (run seed_synthetic_data.py on oil_logistics_test)"
        return {"customer_id": str(customer.id), "location_id": str(inv.location_id),
                "product_id": str(inv.product_id)}
    finally:
        db.close()


@pytest.fixture(scope="module")
def staff():
    """Seeded admin. Temporary users cannot be used here: orders keep a reference to their creator."""
    resp = client.post("/api/v1/auth/login", data={"username": "admin@company.az", "password": "admin123"})
    assert resp.status_code == 200, "Seeded admin missing (run seed_synthetic_data.py on oil_logistics_test)"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def order_body(stock, **overrides):
    body = {"customer_id": stock["customer_id"], "source_location_id": stock["location_id"],
            "items": [{"product_id": stock["product_id"], "quantity": 1}]}
    body.update(overrides)
    return body


def order_count():
    db = SessionLocal()
    try:
        return db.query(Order).count()
    finally:
        db.close()


def reserved(stock):
    db = SessionLocal()
    try:
        return db.query(Inventory).filter_by(location_id=stock["location_id"],
                                             product_id=stock["product_id"]).one().reserved_quantity
    finally:
        db.close()


def create(stock, headers, **overrides):
    return client.post("/api/v1/orders", json=order_body(stock, **overrides), headers=headers)


# --- create validation --------------------------------------------------------

def test_empty_items_rejected(stock, staff):
    assert create(stock, staff, items=[]).status_code == 422


@pytest.mark.parametrize("field", ["customer_id", "source_location_id"])
def test_unknown_customer_or_location_returns_404_and_writes_nothing(stock, staff, field):
    before = order_count()
    resp = create(stock, staff, **{field: str(uuid.uuid4())})
    assert resp.status_code == 404
    assert order_count() == before


def test_unknown_product_returns_404_and_writes_nothing(stock, staff):
    before = order_count()
    resp = create(stock, staff, items=[{"product_id": str(uuid.uuid4()), "quantity": 1}])
    assert resp.status_code == 404
    assert order_count() == before


def test_duplicate_product_returns_400(stock, staff):
    item = {"product_id": stock["product_id"], "quantity": 1}
    assert create(stock, staff, items=[item, item]).status_code == 400


# --- cancel -------------------------------------------------------------------

def cancel(order_id, headers):
    return client.post(f"/api/v1/orders/{order_id}/cancel", headers=headers)


def test_cancel_draft(stock, staff):
    order_id = create(stock, staff).json()["id"]
    resp = cancel(order_id, staff)
    assert resp.status_code == 200
    assert resp.json()["status"] == "cancelled"


def test_cancel_confirmed_releases_reservation(stock, staff):
    start = reserved(stock)
    order_id = create(stock, staff).json()["id"]
    assert client.post(f"/api/v1/orders/{order_id}/confirm", headers=staff).status_code == 200
    assert reserved(stock) == start + 1
    assert cancel(order_id, staff).json()["status"] == "cancelled"
    assert reserved(stock) == start


def test_cancel_twice_returns_400(stock, staff):
    order_id = create(stock, staff).json()["id"]
    cancel(order_id, staff)
    assert cancel(order_id, staff).status_code == 400


def test_cancel_dispatched_returns_400(stock, staff):
    order_id = create(stock, staff).json()["id"]
    client.post(f"/api/v1/orders/{order_id}/confirm", headers=staff)
    assert client.post(f"/api/v1/orders/{order_id}/dispatch", headers=staff).status_code == 200
    assert cancel(order_id, staff).status_code == 400


def test_other_courier_cannot_cancel(stock, staff, auth_headers):
    """A courier who does not own the order cannot see it, so it looks like 404."""
    order_id = create(stock, staff).json()["id"]
    assert cancel(order_id, auth_headers(UserRole.COURIER)).status_code == 404
    cancel(order_id, staff)


def test_cancel_unknown_order_returns_404(staff):
    assert cancel(uuid.uuid4(), staff).status_code == 404


def test_cancel_with_inconsistent_reservation_returns_409_and_changes_nothing(stock, staff):
    order_id = create(stock, staff).json()["id"]
    client.post(f"/api/v1/orders/{order_id}/confirm", headers=staff)

    db = SessionLocal()
    inv = db.query(Inventory).filter_by(location_id=stock["location_id"], product_id=stock["product_id"]).one()
    real_reserved = inv.reserved_quantity
    inv.reserved_quantity = 0  # simulate corrupted stock data
    db.commit()
    try:
        resp = cancel(order_id, staff)
        assert resp.status_code == 409
        db.expire_all()
        assert db.get(Order, uuid.UUID(order_id)).status == "confirmed"
    finally:
        inv.reserved_quantity = real_reserved
        db.commit()
        db.close()
    assert cancel(order_id, staff).status_code == 200
