"""courier ownership of customers, order courier, handovers and order audit log

Revision ID: c3a9e1f4d2b7
Revises: b87a3fb3a072
Create Date: 2026-12-20 23:30:00

Adds (nothing is dropped or renamed):
- customers.courier_id          courier who owns the customer
- orders.courier_id             courier responsible for the order
- customer_courier_history      every assignment / reassignment of a customer
- order_handovers               courier-to-courier handover offers for one order
- order_events                  audit log of every action on an order

Backfill: if exactly one active courier exists, existing customers and orders without a
courier are assigned to that courier (with a history row). Otherwise they stay unassigned.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'c3a9e1f4d2b7'
down_revision: Union[str, Sequence[str], None] = 'b87a3fb3a072'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.add_column('customers', sa.Column('courier_id', UUID, sa.ForeignKey('users.id'), nullable=True))
    op.create_index('ix_customers_courier_id', 'customers', ['courier_id'])
    op.add_column('orders', sa.Column('courier_id', UUID, sa.ForeignKey('users.id'), nullable=True))
    op.create_index('ix_orders_courier_id', 'orders', ['courier_id'])

    op.create_table(
        'customer_courier_history',
        sa.Column('id', UUID, primary_key=True),
        sa.Column('customer_id', UUID, sa.ForeignKey('customers.id'), nullable=False),
        sa.Column('courier_id', UUID, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('assigned_by_id', UUID, sa.ForeignKey('users.id'), nullable=True),
        sa.Column('note', sa.String(255), nullable=True),
        sa.Column('assigned_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ended_at', sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index('ix_customer_courier_history_customer_id', 'customer_courier_history', ['customer_id'])
    op.create_index('uq_customer_open_assignment', 'customer_courier_history', ['customer_id'],
                    unique=True, postgresql_where=sa.text('ended_at IS NULL'))

    op.create_table(
        'order_handovers',
        sa.Column('id', UUID, primary_key=True),
        sa.Column('order_id', UUID, sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('from_courier_id', UUID, sa.ForeignKey('users.id'), nullable=False),
        sa.Column('to_courier_id', UUID, sa.ForeignKey('users.id'), nullable=True),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('note', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('resolved_by_id', UUID, sa.ForeignKey('users.id'), nullable=True),
    )
    op.create_index('ix_order_handovers_order_id', 'order_handovers', ['order_id'])
    op.create_index('uq_order_pending_handover', 'order_handovers', ['order_id'],
                    unique=True, postgresql_where=sa.text("status = 'pending'"))

    op.create_table(
        'order_events',
        sa.Column('id', UUID, primary_key=True),
        sa.Column('order_id', UUID, sa.ForeignKey('orders.id'), nullable=False),
        sa.Column('actor_id', UUID, sa.ForeignKey('users.id'), nullable=True),
        sa.Column('action', sa.String(30), nullable=False),
        sa.Column('from_status', sa.String(30), nullable=True),
        sa.Column('to_status', sa.String(30), nullable=True),
        sa.Column('note', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_order_events_order_id', 'order_events', ['order_id'])

    # --- Backfill (data only) -------------------------------------------------
    conn = op.get_bind()
    couriers = conn.execute(sa.text(
        "SELECT id FROM users WHERE role = 'courier' AND is_active")).scalars().all()
    if len(couriers) == 1:
        params = {"c": couriers[0], "note": "set by migration: only active courier"}
        conn.execute(sa.text(
            "INSERT INTO customer_courier_history (id, customer_id, courier_id, assigned_by_id, note, assigned_at) "
            "SELECT gen_random_uuid(), id, :c, NULL, :note, now() FROM customers WHERE courier_id IS NULL"), params)
        conn.execute(sa.text("UPDATE customers SET courier_id = :c WHERE courier_id IS NULL"), params)
        conn.execute(sa.text(
            "INSERT INTO order_events (id, order_id, actor_id, action, from_status, to_status, note, created_at) "
            "SELECT gen_random_uuid(), id, NULL, 'courier_assigned', status, status, :note, now() "
            "FROM orders WHERE courier_id IS NULL"), params)
        conn.execute(sa.text("UPDATE orders SET courier_id = :c WHERE courier_id IS NULL"), params)
        conn.execute(sa.text(
            "UPDATE deliveries d SET courier_id = o.courier_id FROM orders o "
            "WHERE d.order_id = o.id AND d.courier_id IS NULL"))


def downgrade() -> None:
    op.drop_table('order_events')
    op.drop_index('uq_order_pending_handover', table_name='order_handovers')
    op.drop_table('order_handovers')
    op.drop_index('uq_customer_open_assignment', table_name='customer_courier_history')
    op.drop_table('customer_courier_history')
    op.drop_index('ix_orders_courier_id', table_name='orders')
    op.drop_column('orders', 'courier_id')
    op.drop_index('ix_customers_courier_id', table_name='customers')
    op.drop_column('customers', 'courier_id')
