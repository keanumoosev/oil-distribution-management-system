"""Step 2f: POST /inventory/adjust validates input and uses InventoryService (no 500s)."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Inventory, StockMovement, UserRole

client = TestClient(app)


@pytest.fixture(scope="module")
def admin():
    """Seeded admin. Temporary users cannot be used: stock movements keep a reference to their creator."""
    resp = client.post("/api/v1/auth/login", data={"username": "admin@company.az", "password": "admin123"})
    assert resp.status_code == 200, "Seeded admin missing (run seed_synthetic_data.py on oil_logistics_test)"
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture
def inv():
    db = SessionLocal()
    try:
        row = db.query(Inventory).filter(Inventory.physical_quantity > 0).first()
        assert row, "Seeded inventory missing"
        return {"location_id": str(row.location_id), "product_id": str(row.product_id)}
    finally:
        db.close()


def quantities(inv):
    db = SessionLocal()
    try:
        row = db.query(Inventory).filter_by(**inv).one()
        return row.physical_quantity, row.reserved_quantity
    finally:
        db.close()


def adjust(inv, headers, delta, reason="test"):
    return client.post("/api/v1/inventory/adjust", headers=headers,
                       json={**inv, "quantity_delta": delta, "reason": reason})


def test_add_then_remove_stock(inv, admin):
    physical, _ = quantities(inv)
    resp = adjust(inv, admin, 3, "recount")
    assert resp.status_code == 200
    assert resp.json() == {"message": "Stock adjusted successfully", "new_physical_quantity": physical + 3}
    assert adjust(inv, admin, -3, "recount undo").status_code == 200
    assert quantities(inv)[0] == physical


def test_movement_reason_is_recorded(inv, admin):
    reason = "x" * 30  # longest allowed
    assert adjust(inv, admin, 1, reason).status_code == 200
    db = SessionLocal()
    try:
        movement = db.query(StockMovement).order_by(StockMovement.created_at.desc()).first()
        assert movement.reason == f"manual_adjustment: {reason}"
    finally:
        db.close()
    adjust(inv, admin, -1, "undo")


def test_zero_delta_returns_400(inv, admin):
    assert adjust(inv, admin, 0).status_code == 400


@pytest.mark.parametrize("reason", ["", "   ", "x" * 31])
def test_bad_reason_returns_422(inv, admin, reason):
    assert adjust(inv, admin, 1, reason).status_code == 422


def test_below_reserved_returns_400_and_changes_nothing(inv, admin):
    physical, reserved = quantities(inv)
    resp = adjust(inv, admin, -(physical - reserved) - 1)
    assert resp.status_code == 400
    assert quantities(inv) == (physical, reserved)


@pytest.mark.parametrize("field", ["location_id", "product_id"])
def test_unknown_location_or_product_returns_404(inv, admin, field):
    assert adjust({**inv, field: str(uuid.uuid4())}, admin, 1).status_code == 404


def test_courier_cannot_adjust(inv, auth_headers):
    assert adjust(inv, auth_headers(UserRole.COURIER), 1).status_code == 403
