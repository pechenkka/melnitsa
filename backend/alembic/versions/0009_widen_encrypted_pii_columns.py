from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.alter_column(
        "leads",
        "email",
        existing_type=sa.String(length=255),
        type_=sa.String(length=512),
    )
    op.alter_column(
        "leads",
        "phone",
        existing_type=sa.String(length=50),
        type_=sa.String(length=512),
    )
    op.alter_column(
        "leads",
        "name",
        existing_type=sa.String(length=150),
        type_=sa.String(length=512),
    )
    op.alter_column(
        "subscribers",
        "email",
        existing_type=sa.String(length=255),
        type_=sa.String(length=512),
        existing_nullable=False,
    )

def downgrade() -> None:
    op.alter_column(
        "subscribers",
        "email",
        existing_type=sa.String(length=512),
        type_=sa.String(length=255),
        existing_nullable=False,
    )
    op.alter_column(
        "leads",
        "name",
        existing_type=sa.String(length=512),
        type_=sa.String(length=150),
    )
    op.alter_column(
        "leads",
        "phone",
        existing_type=sa.String(length=512),
        type_=sa.String(length=50),
    )
    op.alter_column(
        "leads",
        "email",
        existing_type=sa.String(length=512),
        type_=sa.String(length=255),
    )
