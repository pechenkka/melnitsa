from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser
    from app.db.models.leads import Subscriber

class Campaign(Base):
    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    subject: Mapped[str] = mapped_column(String(255))


    html_content: Mapped[str] = mapped_column(Text)
    text_content: Mapped[str | None] = mapped_column(Text)


    target_topics: Mapped[list[str] | None] = mapped_column(
        JSONB, default=list
    )
    target_segment: Mapped[str | None] = mapped_column(
        String(50)
    )


    status: Mapped[str] = mapped_column(
        String(30), index=True
    )
    scheduled_at: Mapped[datetime | None]
    sent_at: Mapped[datetime | None]


    total_recipients: Mapped[int] = mapped_column(default=0)
    sent_count: Mapped[int] = mapped_column(default=0)
    failed_count: Mapped[int] = mapped_column(default=0)
    opened_count: Mapped[int] = mapped_column(default=0)
    clicked_count: Mapped[int] = mapped_column(default=0)

    created_by: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


    creator: Mapped["AdminUser"] = relationship()
    events: Mapped[list["CampaignEvent"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Campaign {self.name} [{self.status}]>"

class CampaignEvent(Base):
    __tablename__ = "campaign_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(ForeignKey("campaigns.id"), index=True)
    subscriber_id: Mapped[int] = mapped_column(
        ForeignKey("subscribers.id"), index=True
    )

    event_type: Mapped[str] = mapped_column(
        String(30), index=True
    )


    link_url: Mapped[str | None] = mapped_column(String(500))

    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(300))

    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )


    campaign: Mapped["Campaign"] = relationship(back_populates="events")
    subscriber: Mapped["Subscriber"] = relationship()

    __table_args__ = (
        Index("idx_campaign_events_campaign_type", "campaign_id", "event_type"),
        Index("idx_campaign_events_subscriber", "subscriber_id", "event_type"),
    )

    def __repr__(self) -> str:
        return f"<CampaignEvent {self.event_type} for campaign {self.campaign_id}>"

class AdminNotification(Base):
    __tablename__ = "admin_notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id"), index=True
    )

    type: Mapped[str] = mapped_column(String(50), index=True)


    title: Mapped[str] = mapped_column(String(255))
    message: Mapped[str] = mapped_column(Text)


    related_entity_type: Mapped[str | None] = mapped_column(String(50))
    related_entity_id: Mapped[int | None]

    is_read: Mapped[bool] = mapped_column(default=False, index=True)
    read_at: Mapped[datetime | None]

    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )


    recipient: Mapped["AdminUser"] = relationship()

    __table_args__ = (
        Index("idx_admin_notifications_recipient_read", "recipient_id", "is_read"),
        Index("idx_admin_notifications_type_created", "type", "created_at"),
    )

    def __repr__(self) -> str:
        return f"<AdminNotification {self.type} for user {self.recipient_id}>"
