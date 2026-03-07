from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0014"
down_revision = "0013"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.add_column(
        "leads",
        sa.Column("assigned_to", sa.Integer(), nullable=True),
    )
    op.add_column(
        "leads",
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_leads_assigned_to", "leads", ["assigned_to"])
    op.create_foreign_key(
        "fk_leads_assigned_to_admin_users",
        "leads",
        "admin_users",
        ["assigned_to"],
        ["id"],
        ondelete="SET NULL",
    )

    op.add_column(
        "lead_events",
        sa.Column("created_by", sa.Integer(), nullable=True),
    )
    op.create_index("ix_lead_events_created_by", "lead_events", ["created_by"])
    op.create_foreign_key(
        "fk_lead_events_created_by_admin_users",
        "lead_events",
        "admin_users",
        ["created_by"],
        ["id"],
        ondelete="SET NULL",
    )

def downgrade() -> None:
    op.drop_constraint(
        "fk_lead_events_created_by_admin_users",
        "lead_events",
        type_="foreignkey",
    )
    op.drop_index("ix_lead_events_created_by", table_name="lead_events")
    op.drop_column("lead_events", "created_by")

    op.drop_constraint(
        "fk_leads_assigned_to_admin_users",
        "leads",
        type_="foreignkey",
    )
    op.drop_index("ix_leads_assigned_to", table_name="leads")
    op.drop_column("leads", "assigned_at")
    op.drop_column("leads", "assigned_to")
