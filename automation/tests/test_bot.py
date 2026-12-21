import os
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import create_engine, text

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "x")
from bot import db, reports, state  # noqa: E402

BAKU = ZoneInfo("Asia/Baku")


@pytest.fixture
def engine():
    e = create_engine("sqlite://")
    with e.begin() as c:
        for ddl in [
            "CREATE TABLE locations(id TEXT, name TEXT, is_active BOOL)",
            "CREATE TABLE products(id TEXT, sku TEXT, name TEXT, base_price NUMERIC, is_active BOOL)",
            "CREATE TABLE inventory(id TEXT, location_id TEXT, product_id TEXT, physical_quantity INT, reserved_quantity INT)",
            "CREATE TABLE customers(id TEXT, name TEXT, address TEXT)",
            "CREATE TABLE users(id TEXT, full_name TEXT)",
            "CREATE TABLE orders(id TEXT, order_number TEXT, customer_id TEXT, status TEXT, created_at TIMESTAMP)",
            "CREATE TABLE order_items(id TEXT, order_id TEXT, quantity INT, unit_price NUMERIC)",
            "CREATE TABLE deliveries(id TEXT, order_id TEXT, courier_id TEXT, status TEXT, created_at TIMESTAMP)",
            "INSERT INTO locations VALUES('L1','Mərkəzi anbar',1)",
            "INSERT INTO products VALUES('P1','ETEC-5W30-4L','E-TEC 5W-30 4L',30,1),('P2','ETEC-10W40-1L','E-TEC 10W-40 1L',10,1)",
            "INSERT INTO inventory VALUES('I1','L1','P1',100,10),('I2','L1','P2',25,10)",
            "INSERT INTO customers VALUES('C1','Test MMC','Bakı')",
            "INSERT INTO users VALUES('U1','Kuryer Əli')",
        ]:
            c.execute(text(ddl))
    return e


def test_low_stock_threshold(engine):
    rows = db.low_stock(engine, 20)
    assert [r["sku"] for r in rows] == ["ETEC-10W40-1L"]  # 25-10 = 15 <= 20
    assert rows[0]["available"] == 15


def test_stock_by_location(engine):
    r = db.stock_by_location(engine)[0]
    assert (r["physical"], r["reserved"]) == (125, 20)
    assert float(r["value"]) == 100 * 30 + 25 * 10


def test_orders_today_counts_only_today(engine):
    now = datetime(2026, 12, 20, 12, 0, tzinfo=BAKU)
    with engine.begin() as c:
        c.execute(text("INSERT INTO orders VALUES('O1','ORD-1','C1','confirmed',:t)"),
                  {"t": datetime(2026, 12, 20, 6, 0, tzinfo=timezone.utc).replace(tzinfo=None)})
        c.execute(text("INSERT INTO orders VALUES('O2','ORD-2','C1','confirmed',:t)"),
                  {"t": datetime(2026, 12, 18, 6, 0)})
        c.execute(text("INSERT INTO order_items VALUES('X1','O1',2,30),('X2','O2',1,10)"))
    rows = db.orders_today(engine, BAKU, now)
    assert len(rows) == 1 and rows[0]["orders"] == 1 and float(rows[0]["total"]) == 60


def test_active_deliveries(engine):
    with engine.begin() as c:
        c.execute(text("INSERT INTO orders VALUES('O1','ORD-1','C1','dispatched',NULL)"))
        c.execute(text("INSERT INTO deliveries VALUES('D1','O1','U1','in_transit',NULL)"))
    rows = db.active_deliveries(engine)
    assert rows[0]["courier"] == "Kuryer Əli"


def test_format_escapes_html():
    msg = reports.fmt_low_stock(
        [{"sku": "A<b>", "name": "X&Y", "location": "L", "available": 0, "physical": 1, "reserved": 1}], 20)
    assert "A&lt;b&gt;" in msg and "X&amp;Y" in msg and "🔴" in msg


def test_state_only_new_alerts(tmp_path):
    rows = [{"sku": "A", "location": "L"}, {"sku": "B", "location": "L"}]
    fresh, keys = state.new_alerts(rows, {"A@L"})
    assert [r["sku"] for r in fresh] == ["B"]
    p = str(tmp_path / "s.json")
    state.save(p, keys)
    assert state.load(p) == {"A@L", "B@L"}


def test_access_control_denies_strangers_and_empty_list():
    os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test")
    from bot.main import is_allowed
    assert is_allowed(1, {1, 2}) is True
    assert is_allowed(3, {1, 2}) is False
    assert is_allowed(1, set()) is False  # empty list = nobody, not everybody
