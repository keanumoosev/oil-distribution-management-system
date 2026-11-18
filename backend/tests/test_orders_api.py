import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.db.session import SessionLocal
from app.models.models import Location, Product, Customer, Inventory

client = TestClient(app)

@pytest.fixture(scope="module")
def test_db():
    db = SessionLocal()
    yield db
    db.close()

@pytest.fixture(scope="module")
def admin_token(test_db: Session):
    """Logs in as the seeded admin user and returns a valid JWT token."""
    response = client.post(
        "/api/v1/auth/login",
        data={"username": "admin@company.az", "password": "admin123"},
    )
    return response.json()["access_token"]

def test_full_order_lifecycle(test_db: Session, admin_token: str):
    """Tests the state machine: Draft -> Confirmed -> Dispatched and verifies inventory logic."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    
    # 1. Fetch existing IDs from our seeded database
    location = test_db.query(Location).first()
    customer = test_db.query(Customer).first()
    product = test_db.query(Product).first()
    
    assert location and customer and product, "Seeded data is missing!"

    # Record initial inventory state
    initial_inventory = test_db.query(Inventory).filter_by(
        location_id=location.id, product_id=product.id
    ).first()
    initial_physical = initial_inventory.physical_quantity
    initial_reserved = initial_inventory.reserved_quantity

    order_qty = 2

    # 2. Create DRAFT Order
    order_data = {
        "customer_id": str(customer.id),
        "source_location_id": str(location.id),
        "items": [
            {"product_id": str(product.id), "quantity": order_qty}
        ]
    }
    create_resp = client.post("/api/v1/orders", json=order_data, headers=headers)
    assert create_resp.status_code == 200
    order_id = create_resp.json()["id"]
    assert create_resp.json()["status"] == "draft"

    # 3. Confirm Order (Should increase reserved_quantity)
    confirm_resp = client.post(f"/api/v1/orders/{order_id}/confirm", headers=headers)
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["status"] == "confirmed"

    test_db.refresh(initial_inventory)
    assert initial_inventory.reserved_quantity == initial_reserved + order_qty
    assert initial_inventory.physical_quantity == initial_physical # Physical stock MUST remain untouched here

    # 4. Dispatch Order (Should deduct both physical and reserved)
    dispatch_resp = client.post(f"/api/v1/orders/{order_id}/dispatch", headers=headers)
    assert dispatch_resp.status_code == 200
    assert dispatch_resp.json()["status"] == "dispatched"

    test_db.refresh(initial_inventory)
    assert initial_inventory.reserved_quantity == initial_reserved # Reservation is released
    assert initial_inventory.physical_quantity == initial_physical - order_qty # Physical stock is gone