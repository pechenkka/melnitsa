from alembic import op
import sqlalchemy as sa


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.alter_column(
        "lead_events",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=True,
        existing_nullable=False,
    )

def downgrade() -> None:

    op.alter_column(
        "lead_events",
        "lead_id",
        existing_type=sa.Integer(),
        nullable=False,
        existing_nullable=True,
    )
