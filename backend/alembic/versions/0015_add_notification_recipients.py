from __future__ import annotations

import sqlalchemy as sa
from alembic import op


revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None

def upgrade() -> None:

    op.create_table(
        "notification_recipients",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("email", sa.String(512), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=True),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("1"),
        ),
        sa.Column("lead_types", sa.JSON(), nullable=True),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
        sa.UniqueConstraint("email", name="uq_notification_recipients_email"),
    )
    op.create_index(
        "ix_notification_recipients_is_active",
        "notification_recipients",
        ["is_active"],
    )
    op.create_index(
        "ix_notification_recipients_priority",
        "notification_recipients",
        ["priority"],
    )

    op.create_table(
        "notification_delivery_log",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column(
            "lead_id",
            sa.Integer(),
            sa.ForeignKey("leads.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "recipients_to",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "recipients_cc",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "sent_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
    )
    op.create_index(
        "ix_notification_delivery_log_lead_id",
        "notification_delivery_log",
        ["lead_id"],
    )
    op.create_index(
        "ix_notification_delivery_log_sent_at",
        "notification_delivery_log",
        ["sent_at"],
    )

def downgrade() -> None:
    op.drop_index(
        "ix_notification_delivery_log_sent_at",
        table_name="notification_delivery_log",
    )
    op.drop_index(
        "ix_notification_delivery_log_lead_id",
        table_name="notification_delivery_log",
    )
    op.drop_table("notification_delivery_log")

    op.drop_index(
        "ix_notification_recipients_priority",
        table_name="notification_recipients",
    )
    op.drop_index(
        "ix_notification_recipients_is_active",
        table_name="notification_recipients",
    )
    op.drop_table("notification_recipients")
