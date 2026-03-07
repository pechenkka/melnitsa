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


    op.add_column(
        "subscribers",
        sa.Column("name", sa.String(length=150), nullable=True),
    )


    op.add_column(
        "subscribers",
        sa.Column(
            "subscribed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

def downgrade() -> None:
    op.drop_column("subscribers", "subscribed_at")
    op.drop_column("subscribers", "name")
    op.drop_column("leads", "pii_hash")
    op.drop_column("leads", "direction")
