"""add shared_resources, resource_usage tables and factory industry

Revision ID: a1b2c3d4e5f6
Revises: f1a2b3c4d5e6
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from app.db.types import UUID

revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "f1a2b3c4d5e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("factory_sites", sa.Column("industry", sa.String(length=30), nullable=True, server_default="custom"))
    op.create_table(
        "shared_resources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("factory_id", UUID(as_uuid=True), sa.ForeignKey("factory_sites.id"), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("unit", sa.String(length=30), nullable=True, server_default="h"),
        sa.Column("capacity", sa.Numeric(14, 4), nullable=False),
        sa.Column("cost_per_unit", sa.Numeric(14, 4), nullable=True, server_default="0"),
    )
    op.create_table(
        "resource_usage",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("product_id", UUID(as_uuid=True), sa.ForeignKey("products.id"), nullable=False),
        sa.Column("resource_id", UUID(as_uuid=True), sa.ForeignKey("shared_resources.id"), nullable=False),
        sa.Column("qty_per_unit", sa.Numeric(14, 6), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("resource_usage")
    op.drop_table("shared_resources")
    op.drop_column("factory_sites", "industry")
