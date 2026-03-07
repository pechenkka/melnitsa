from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "admin_notifications",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "recipient_id",
            sa.Integer(),
            sa.ForeignKey("admin_users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("notification_type", sa.String(50), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "severity",
            sa.String(20),
            nullable=False,
            server_default="info",
        ),
        sa.Column("related_entity_type", sa.String(50), nullable=True),
        sa.Column("related_entity_id", sa.Integer(), nullable=True),
        sa.Column("action_url", sa.String(500), nullable=True),
        sa.Column(
            "is_read",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
    )
    op.create_index(
        "ix_admin_notifications_recipient_id",
        "admin_notifications",
        ["recipient_id"],
    )
    op.create_index(
        "ix_admin_notifications_is_read",
        "admin_notifications",
        ["is_read"],
    )
    op.create_index(
        "ix_admin_notifications_recipient_read",
        "admin_notifications",
        ["recipient_id", "is_read"],
    )
    op.create_index(
        "ix_admin_notifications_type_created",
        "admin_notifications",
        ["notification_type", "created_at"],
    )

def downgrade() -> None:
    op.drop_index("ix_admin_notifications_type_created", table_name="admin_notifications")
    op.drop_index("ix_admin_notifications_recipient_read", table_name="admin_notifications")
    op.drop_index("ix_admin_notifications_is_read", table_name="admin_notifications")
    op.drop_index("ix_admin_notifications_recipient_id", table_name="admin_notifications")
    op.drop_table("admin_notifications")
