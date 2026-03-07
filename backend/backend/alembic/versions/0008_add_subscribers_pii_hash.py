from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("subscribers")}
    if "pii_hash" not in columns:
        op.add_column(
            "subscribers",
            sa.Column("pii_hash", sa.String(length=255), nullable=True),
        )

def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    columns = {col["name"] for col in inspector.get_columns("subscribers")}
    if "pii_hash" in columns:
        op.drop_column("subscribers", "pii_hash")
