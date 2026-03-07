from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.add_column(
        "leads",
        sa.Column("direction", sa.String(length=120), nullable=True),
    )


    op.add_column(
        "leads",
        sa.Column("pii_hash", sa.String(length=255), nullable=True),
    )

def downgrade() -> None:
    op.drop_column("leads", "pii_hash")
    op.drop_column("leads", "direction")
