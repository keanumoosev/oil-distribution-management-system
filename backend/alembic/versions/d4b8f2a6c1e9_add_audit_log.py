"""add audit_log table (admin audit log)

Revision ID: d4b8f2a6c1e9
Revises: c3a9e1f4d2b7
Create Date: 2026-12-22 10:00:00

Creates only the new table audit_log and its indexes. No existing table is changed.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = 'd4b8f2a6c1e9'
down_revision: Union[str, Sequence[str], None] = 'c3a9e1f4d2b7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        'audit_log',
        sa.Column('id', UUID, primary_key=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('actor_id', UUID, sa.ForeignKey('users.id'), nullable=True),
        sa.Column('actor_email', sa.String(255), nullable=True),
        sa.Column('action', sa.String(40), nullable=False),
        sa.Column('entity_type', sa.String(30), nullable=False),
        sa.Column('entity_id', sa.String(64), nullable=True),
        sa.Column('summary', sa.String(255), nullable=False),
        sa.Column('details', postgresql.JSONB, nullable=True),
        sa.Column('method', sa.String(10), nullable=True),
        sa.Column('path', sa.String(255), nullable=True),
        sa.Column('status_code', sa.Integer, nullable=True),
        sa.Column('ip', sa.String(45), nullable=True),
    )
    op.create_index('ix_audit_log_created_at', 'audit_log', ['created_at'])
    op.create_index('ix_audit_log_actor_id', 'audit_log', ['actor_id'])
    op.create_index('ix_audit_log_action', 'audit_log', ['action'])
    op.create_index('ix_audit_log_entity_type', 'audit_log', ['entity_type'])


def downgrade() -> None:
    op.drop_index('ix_audit_log_entity_type', table_name='audit_log')
    op.drop_index('ix_audit_log_action', table_name='audit_log')
    op.drop_index('ix_audit_log_actor_id', table_name='audit_log')
    op.drop_index('ix_audit_log_created_at', table_name='audit_log')
    op.drop_table('audit_log')
