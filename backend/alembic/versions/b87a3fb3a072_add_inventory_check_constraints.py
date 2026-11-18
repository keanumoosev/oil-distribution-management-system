"""add_inventory_check_constraints

Revision ID: b87a3fb3a072
Revises: 4020e4b8748f
Create Date: 2026-10-22 19:44:46.259266

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b87a3fb3a072'
down_revision: Union[str, Sequence[str], None] = '4020e4b8748f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    # Add strict inventory checks
    op.create_check_constraint('chk_physical_qty_positive', 'inventory', 'physical_quantity >= 0')
    op.create_check_constraint('chk_reserved_qty_positive', 'inventory', 'reserved_quantity >= 0')
    op.create_check_constraint('chk_reserved_less_than_physical', 'inventory', 'reserved_quantity <= physical_quantity')

def downgrade() -> None:
    op.drop_constraint('chk_physical_qty_positive', 'inventory', type_='check')
    op.drop_constraint('chk_reserved_qty_positive', 'inventory', type_='check')
    op.drop_constraint('chk_reserved_less_than_physical', 'inventory', type_='check')