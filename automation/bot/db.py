"""Verilənlər bazası sorğuları (yalnız oxuma - bot bazaya yazmır).

Sorğular SQLAlchemy Core + parametrlərlə yazılıb ki, həm PostgreSQL-də (prod),
həm SQLite-da (testlər) işləsin.
"""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine


def make_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, future=True)


def stock_by_location(engine: Engine) -> list[dict]:
    sql = text(
        """
        SELECT l.name AS location,
               COUNT(*) AS skus,
               SUM(i.physical_quantity) AS physical,
               SUM(i.reserved_quantity) AS reserved,
               SUM(i.physical_quantity * p.base_price) AS value
        FROM inventory i
        JOIN locations l ON l.id = i.location_id
        JOIN products  p ON p.id = i.product_id
        WHERE p.is_active = :t AND l.is_active = :t
        GROUP BY l.name
        ORDER BY l.name
        """
    )
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(sql, {"t": True})]


def low_stock(engine: Engine, threshold: int) -> list[dict]:
    sql = text(
        """
        SELECT p.sku, p.name, l.name AS location,
               i.physical_quantity AS physical,
               i.reserved_quantity AS reserved,
               (i.physical_quantity - i.reserved_quantity) AS available
        FROM inventory i
        JOIN products  p ON p.id = i.product_id
        JOIN locations l ON l.id = i.location_id
        WHERE p.is_active = :t AND l.is_active = :t
          AND (i.physical_quantity - i.reserved_quantity) <= :thr
        ORDER BY available ASC, p.name
        """
    )
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(sql, {"t": True, "thr": threshold})]


def day_bounds_utc(tz: ZoneInfo, now: datetime | None = None) -> tuple[datetime, datetime]:
    """Yerli vaxtla 'bu gün'ün başlanğıc/sonunu UTC-də qaytarır."""
    now = (now or datetime.now(timezone.utc)).astimezone(tz)
    start = datetime.combine(now.date(), time.min, tzinfo=tz)
    return start.astimezone(timezone.utc), (start + timedelta(days=1)).astimezone(timezone.utc)


def orders_today(engine: Engine, tz: ZoneInfo, now: datetime | None = None) -> list[dict]:
    start, end = day_bounds_utc(tz, now)
    sql = text(
        """
        SELECT o.status AS status,
               COUNT(DISTINCT o.id) AS orders,
               COALESCE(SUM(oi.quantity * oi.unit_price), 0) AS total
        FROM orders o
        LEFT JOIN order_items oi ON oi.order_id = o.id
        WHERE o.created_at >= :s AND o.created_at < :e
        GROUP BY o.status
        ORDER BY o.status
        """
    )
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(sql, {"s": start, "e": end})]


def active_deliveries(engine: Engine) -> list[dict]:
    sql = text(
        """
        SELECT o.order_number, c.name AS customer, c.address,
               d.status, u.full_name AS courier
        FROM deliveries d
        JOIN orders    o ON o.id = d.order_id
        JOIN customers c ON c.id = o.customer_id
        LEFT JOIN users u ON u.id = d.courier_id
        WHERE d.status IN ('pending','assigned','picked_up','in_transit')
        ORDER BY d.created_at
        LIMIT 30
        """
    )
    with engine.connect() as c:
        return [dict(r._mapping) for r in c.execute(sql)]
