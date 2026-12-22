"""add roof_outlines

Revision ID: c3a7f1e2b604
Revises: 94d1d1dd57a5
Create Date: 2026-12-22 10:30:00

"""
from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3a7f1e2b604"
down_revision: Union[str, Sequence[str], None] = "94d1d1dd57a5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "roof_outlines",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("building_id", sa.String(length=36), nullable=False),
        sa.Column("area_m2", sa.Float(), nullable=False),
        sa.Column("parts_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["building_id"], ["buildings.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_roof_outlines_building_id"), "roof_outlines", ["building_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_roof_outlines_building_id"), table_name="roof_outlines")
    op.drop_table("roof_outlines")
