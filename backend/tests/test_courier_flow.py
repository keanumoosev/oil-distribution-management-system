"""Step 3: couriers own customers and orders, hand orders over, and every action is logged."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.main import app
from app.models.models import Delivery, Inventory, UserRole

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


def post(path, headers, json=None):
    return client.post(f"{API}{path}", headers=headers, json=json)


def get(path, headers):
    return client.get(f"{API}{path}", headers=headers)


def new_customer(headers):
    resp = post("/customers", headers, {"name": f"Shop {uuid.uuid4().hex[:6]}", "phone": "+994", "address": "x"})
    assert resp.status_code == 200
    return resp.json()["id"]


def new_order(headers, customer_id, stock, **extra):
    body = {"customer_id": customer_id, "source_location_id": stock["location_id"],
            "items": [{"product_id": stock["product_id"], "quantity": 1}], **extra}
    return post("/orders", headers, body)


def order_ids(headers):
    return {o["id"] for o in get("/orders", headers).json()}


def actions(order_id, headers):
    return [e["action"] for e in get(f"/orders/{order_id}/events", headers).json()]


# --- ownership --------------------------------------------------------------------

def test_full_courier_flow_is_logged(courier_a, admin, stock, make_user):
    a_id, a = courier_a
    customer_id = new_customer(a)
    resp = new_order(a, customer_id, stock)
    assert resp.status_code == 200
    order = resp.json()
    assert order["courier_id"] == str(a_id)

    assert post(f"/orders/{order['id']}/confirm", a).status_code == 200
    assert post(f"/orders/{order['id']}/dispatch", a).status_code == 200
    _, employee = make_user(UserRole.EMPLOYEE)
    assert post(f"/orders/{order['id']}/check-load", employee, {"note": "2 boxes OK"}).status_code == 200
    assert post(f"/orders/{order['id']}/deliver", a).json()["status"] == "delivered"

    assert actions(order["id"], admin) == ["created", "confirmed", "dispatched", "load_checked", "delivered"]
    events = get(f"/orders/{order['id']}/events", admin).json()
    assert events[3]["note"] == "2 boxes OK"
    assert events[0]["actor"]["id"] == str(a_id)

    db = SessionLocal()
    try:
        delivery = db.query(Delivery).filter_by(order_id=uuid.UUID(order["id"])).one()
        assert str(delivery.courier_id) == str(a_id)
        assert delivery.dispatched_at and delivery.delivered_at
    finally:
        db.close()


def test_courier_sees_only_own_customers_and_orders(courier_a, courier_b, admin, stock):
    _, a = courier_a
    _, b = courier_b
    customer_id = new_customer(a)
    order_id = new_order(a, customer_id, stock).json()["id"]

    assert customer_id not in {c["id"] for c in get("/customers", b).json()}
    assert order_id in order_ids(a)
    assert order_id not in order_ids(b)
    assert order_id in order_ids(admin)
    assert post(f"/orders/{order_id}/confirm", b).status_code == 404
    assert get(f"/orders/{order_id}/events", b).status_code == 404
    assert new_order(b, customer_id, stock).status_code == 403
    post(f"/orders/{order_id}/cancel", a)


def test_staff_can_filter_orders_by_courier(courier_a, admin, stock):
    a_id, a = courier_a
    order_id = new_order(a, new_customer(a), stock).json()["id"]
    filtered = get(f"/orders?courier_id={a_id}", admin).json()
    assert [o["id"] for o in filtered] == [order_id]
    post(f"/orders/{order_id}/cancel", a)


# --- handover ---------------------------------------------------------------------

def test_handover_to_named_courier(courier_a, courier_b, admin, stock):
    a_id, a = courier_a
    b_id, b = courier_b
    customer_id = new_customer(a)
    order_id = new_order(a, customer_id, stock).json()["id"]
    post(f"/orders/{order_id}/confirm", a)

    offer = post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(b_id), "note": "busy"})
    assert offer.status_code == 200
    handover_id = offer.json()["id"]
    assert handover_id in {h["id"] for h in get("/orders/handovers", b).json()}

    accepted = post(f"/orders/handovers/{handover_id}/accept", b)
    assert accepted.status_code == 200
    assert accepted.json()["courier_id"] == str(b_id)
    assert order_id in order_ids(b) and order_id not in order_ids(a)

    # The customer stays with courier A; courier B finishes the order.
    assert customer_id in {c["id"] for c in get("/customers", a).json()}
    assert post(f"/orders/{order_id}/dispatch", b).status_code == 200
    assert post(f"/orders/{order_id}/deliver", b).status_code == 200
    assert actions(order_id, admin) == ["created", "confirmed", "handover_offered", "handover_accepted",
                                        "dispatched", "delivered"]

    db = SessionLocal()
    try:
        assert str(db.query(Delivery).filter_by(order_id=uuid.UUID(order_id)).one().courier_id) == str(b_id)
    finally:
        db.close()


def test_open_handover_any_courier_can_accept(courier_a, courier_b, stock):
    _, a = courier_a
    b_id, b = courier_b
    order_id = new_order(a, new_customer(a), stock).json()["id"]
    handover_id = post(f"/orders/{order_id}/handover", a, {}).json()["id"]

    assert post(f"/orders/handovers/{handover_id}/accept", a).status_code == 400  # own offer
    assert handover_id in {h["id"] for h in get("/orders/handovers", b).json()}
    assert post(f"/orders/handovers/{handover_id}/accept", b).json()["courier_id"] == str(b_id)
    post(f"/orders/{order_id}/cancel", b)


def test_named_handover_hidden_from_third_courier(courier_a, courier_b, make_user, stock):
    _, a = courier_a
    b_id, _ = courier_b
    _, c = make_user(UserRole.COURIER)
    order_id = new_order(a, new_customer(a), stock).json()["id"]
    handover_id = post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(b_id)}).json()["id"]
    assert handover_id not in {h["id"] for h in get("/orders/handovers", c).json()}
    assert post(f"/orders/handovers/{handover_id}/accept", c).status_code == 404
    post(f"/orders/{order_id}/cancel", a)


def test_decline_and_withdraw(courier_a, courier_b, stock):
    a_id, a = courier_a
    b_id, b = courier_b
    order_id = new_order(a, new_customer(a), stock).json()["id"]

    h1 = post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(b_id)}).json()["id"]
    assert post(f"/orders/{order_id}/handover", a, {}).status_code == 409  # one pending at a time
    assert post(f"/orders/handovers/{h1}/decline", b).json()["status"] == "declined"
    assert order_id in order_ids(a)

    h2 = post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(b_id)}).json()["id"]
    assert post(f"/orders/handovers/{h2}/withdraw", b).status_code == 403
    assert post(f"/orders/handovers/{h2}/withdraw", a).json()["status"] == "cancelled"
    assert post(f"/orders/handovers/{h2}/accept", b).status_code == 400
    post(f"/orders/{order_id}/cancel", a)


def test_loaded_order_cannot_be_handed_over_and_pending_offer_is_cancelled(courier_a, courier_b, stock):
    _, a = courier_a
    b_id, b = courier_b
    order_id = new_order(a, new_customer(a), stock).json()["id"]
    post(f"/orders/{order_id}/confirm", a)
    handover_id = post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(b_id)}).json()["id"]

    assert post(f"/orders/{order_id}/dispatch", a).status_code == 200
    assert post(f"/orders/handovers/{handover_id}/accept", b).status_code == 400  # auto-cancelled
    assert post(f"/orders/{order_id}/handover", a, {}).status_code == 400
    post(f"/orders/{order_id}/deliver", a)


def test_cannot_hand_over_to_non_courier(courier_a, make_user, stock):
    _, a = courier_a
    employee_id, _ = make_user(UserRole.EMPLOYEE)
    order_id = new_order(a, new_customer(a), stock).json()["id"]
    assert post(f"/orders/{order_id}/handover", a, {"to_courier_id": str(employee_id)}).status_code == 400
    post(f"/orders/{order_id}/cancel", a)


# --- admin control ------------------------------------------------------------------

def test_admin_changes_order_courier_employee_cannot(courier_a, courier_b, admin, make_user, stock):
    _, a = courier_a
    b_id, b = courier_b
    _, employee = make_user(UserRole.EMPLOYEE)
    order_id = new_order(a, new_customer(a), stock).json()["id"]

    assert client.put(f"{API}/orders/{order_id}/courier", headers=employee,
                      json={"courier_id": str(b_id)}).status_code == 403
    resp = client.put(f"{API}/orders/{order_id}/courier", headers=admin,
                      json={"courier_id": str(b_id), "note": "A is sick"})
    assert resp.status_code == 200 and resp.json()["courier_id"] == str(b_id)
    assert actions(order_id, admin)[-1] == "courier_changed"
    post(f"/orders/{order_id}/cancel", b)


def test_courier_override_on_create_is_admin_only(courier_a, courier_b, admin, make_user, stock):
    _, a = courier_a
    b_id, _ = courier_b
    _, employee = make_user(UserRole.EMPLOYEE)
    customer_id = new_customer(a)

    assert new_order(employee, customer_id, stock, courier_id=str(b_id)).status_code == 403
    resp = new_order(admin, customer_id, stock, courier_id=str(b_id))
    assert resp.status_code == 200 and resp.json()["courier_id"] == str(b_id)
    post(f"/orders/{resp.json()['id']}/cancel", admin)


def test_admin_reassigns_customer_history_kept_open_orders_stay(courier_a, courier_b, admin, stock):
    a_id, a = courier_a
    b_id, b = courier_b
    customer_id = new_customer(a)
    order_id = new_order(a, customer_id, stock).json()["id"]

    assert client.put(f"{API}/customers/{customer_id}/courier", headers=a,
                      json={"courier_id": str(b_id)}).status_code == 403
    resp = client.put(f"{API}/customers/{customer_id}/courier", headers=admin,
                      json={"courier_id": str(b_id), "note": "A left the company"})
    assert resp.status_code == 200 and resp.json()["courier_id"] == str(b_id)

    history = get(f"/customers/{customer_id}/history", admin).json()
    assert [h["courier_id"] for h in history] == [str(a_id), str(b_id)]
    assert history[0]["ended_at"] is not None and history[1]["ended_at"] is None

    assert order_id in order_ids(a)  # the open order stays with A
    assert new_order(b, customer_id, stock).json()["courier_id"] == str(b_id)  # new orders go to B
    post(f"/orders/{order_id}/cancel", a)
    for o in get(f"/orders?courier_id={b_id}", admin).json():
        post(f"/orders/{o['id']}/cancel", admin)


def test_couriers_list(courier_a, admin):
    a_id, a = courier_a
    couriers = get("/users/couriers", a).json()
    assert str(a_id) in {c["id"] for c in couriers}
    assert set(couriers[0]) == {"id", "full_name"}
