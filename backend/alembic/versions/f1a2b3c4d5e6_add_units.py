"""add unit columns to products and raw_materials

Revision ID: f1a2b3c4d5e6
Revises: 28768de68c01
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "f1a2b3c4d5e6"
down_revision: Union[str, Sequence[str], None] = "28768de68c01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("products", sa.Column("unit", sa.String(length=30), nullable=True, server_default="unit"))
    op.add_column("raw_materials", sa.Column("unit", sa.String(length=30), nullable=True, server_default="unit"))


def downgrade() -> None:
    op.drop_column("raw_materials", "unit")
    op.drop_column("products", "unit")
