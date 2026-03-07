from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None

def upgrade() -> None:

    bind = op.get_bind()
    dialect_name = bind.dialect.name


    if dialect_name == "postgresql":
        json_type = postgresql.JSONB
    else:
        json_type = sa.JSON


    op.add_column("subscribers", sa.Column("subscription_topics", json_type, nullable=True))
    op.add_column("subscribers", sa.Column("opt_in_confirmed", sa.Boolean(), nullable=False, server_default="0"))
    op.add_column("subscribers", sa.Column("opt_in_token", sa.String(length=64), nullable=True))
    op.add_column("subscribers", sa.Column("opt_in_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscribers", sa.Column("unsubscribe_token", sa.String(length=64), nullable=True))
    op.add_column("subscribers", sa.Column("unsubscribed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("subscribers", sa.Column("emails_sent", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("subscribers", sa.Column("emails_opened", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("subscribers", sa.Column("emails_clicked", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("subscribers", sa.Column("last_email_sent_at", sa.DateTime(timezone=True), nullable=True))


    op.create_index("idx_subscribers_confirmed_active", "subscribers", ["opt_in_confirmed", "is_active"])
    op.create_index("idx_subscribers_opt_in_token", "subscribers", ["opt_in_token"])
    op.create_index("idx_subscribers_unsubscribe_token", "subscribers", ["unsubscribe_token"])


    op.execute("UPDATE subscribers SET opt_in_confirmed = 1 WHERE is_active = 1")


    op.create_table(
        "campaigns",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("html_content", sa.Text(), nullable=False),
        sa.Column("text_content", sa.Text(), nullable=True),
        sa.Column("target_topics", json_type, nullable=True),
        sa.Column("target_segment", sa.String(length=50), nullable=True),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("total_recipients", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("sent_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("failed_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("opened_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("clicked_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["created_by"], ["admin_users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_campaigns_status", "campaigns", ["status"])
    op.create_index("idx_campaigns_scheduled_at", "campaigns", ["scheduled_at"])


    op.create_table(
        "campaign_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campaign_id", sa.Integer(), nullable=False),
        sa.Column("subscriber_id", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=30), nullable=False),
        sa.Column("link_url", sa.String(length=500), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=True),
        sa.Column("user_agent", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["campaign_id"], ["campaigns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["subscriber_id"], ["subscribers.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_campaign_events_campaign_id", "campaign_events", ["campaign_id"])
    op.create_index("idx_campaign_events_subscriber_id", "campaign_events", ["subscriber_id"])
    op.create_index("idx_campaign_events_event_type", "campaign_events", ["event_type"])
    op.create_index("idx_campaign_events_created_at", "campaign_events", ["created_at"])
    op.create_index("idx_campaign_events_campaign_type", "campaign_events", ["campaign_id", "event_type"])
    op.create_index("idx_campaign_events_subscriber_type", "campaign_events", ["subscriber_id", "event_type"])


    op.create_table(
        "admin_notifications",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("recipient_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("related_entity_type", sa.String(length=50), nullable=True),
        sa.Column("related_entity_id", sa.Integer(), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default="0"),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["recipient_id"], ["admin_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("idx_admin_notifications_recipient_id", "admin_notifications", ["recipient_id"])
    op.create_index("idx_admin_notifications_is_read", "admin_notifications", ["is_read"])
    op.create_index("idx_admin_notifications_created_at", "admin_notifications", ["created_at"])
    op.create_index("idx_admin_notifications_recipient_read", "admin_notifications", ["recipient_id", "is_read"])
    op.create_index("idx_admin_notifications_type_created", "admin_notifications", ["type", "created_at"])

def downgrade() -> None:

    op.drop_table("admin_notifications")
    op.drop_table("campaign_events")
    op.drop_table("campaigns")


    op.drop_index("idx_subscribers_unsubscribe_token", "subscribers")
    op.drop_index("idx_subscribers_opt_in_token", "subscribers")
    op.drop_index("idx_subscribers_confirmed_active", "subscribers")


    op.drop_column("subscribers", "last_email_sent_at")
    op.drop_column("subscribers", "emails_clicked")
    op.drop_column("subscribers", "emails_opened")
    op.drop_column("subscribers", "emails_sent")
    op.drop_column("subscribers", "unsubscribed_at")
    op.drop_column("subscribers", "unsubscribe_token")
    op.drop_column("subscribers", "opt_in_confirmed_at")
    op.drop_column("subscribers", "opt_in_token")
    op.drop_column("subscribers", "opt_in_confirmed")
    op.drop_column("subscribers", "subscription_topics")
