
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

class Lead(Base):
    __tablename__ = "leads"
    __table_args__ = (
        CheckConstraint(
            "extra_json IS NULL OR JSON_TYPE(extra_json) = 'OBJECT'",
            name="ck_leads_extra_json_object",
        ),
        Index("ix_leads_email", "email"),
        Index("ix_leads_status", "status"),
        Index("ix_leads_assigned_to", "assigned_to"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)


    email: Mapped[str | None] = mapped_column(String(512))
    phone: Mapped[str | None] = mapped_column(String(512))
    name: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str | None] = mapped_column(String(60))
    source: Mapped[str | None] = mapped_column(String(120))
    direction: Mapped[str | None] = mapped_column(String(120))
    notes: Mapped[str | None] = mapped_column(Text)
    pii_hash: Mapped[str | None] = mapped_column(String(255))
    extra_json: Mapped[dict[str, object] | None] = mapped_column(JSON)


    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )
    assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    events: Mapped[list[LeadEvent]] = relationship(
        back_populates="lead", cascade="all, delete"
    )

class LeadEvent(Base):
    __tablename__ = "lead_events"
    __table_args__ = (
        CheckConstraint(
            "extra_json IS NULL OR JSON_TYPE(extra_json) = 'OBJECT'",
            name="ck_lead_events_extra_json_object",
        ),
        Index("ix_lead_events_lead_id", "lead_id"),
        Index("ix_lead_events_event_type", "event_type"),
        Index("ix_lead_events_created_by", "created_by"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lead_id: Mapped[int | None] = mapped_column(
        ForeignKey("leads.id", ondelete="CASCADE"), nullable=True
    )
    event_type: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    extra_json: Mapped[dict[str, object] | None] = mapped_column(JSON)


    created_by: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    lead: Mapped[Lead | None] = relationship(back_populates="events")

class Subscriber(Base):
    __tablename__ = "subscribers"
    __table_args__ = (
        CheckConstraint(
            "extra_json IS NULL OR JSON_TYPE(extra_json) = 'OBJECT'",
            name="ck_subscribers_extra_json_object",
        ),
        Index("ix_subscribers_email", "email"),
        Index("ix_subscribers_confirmed_active", "opt_in_confirmed", "is_active"),
        Index("ix_subscribers_opt_in_token", "opt_in_token"),
        Index("ix_subscribers_unsubscribe_token", "unsubscribe_token"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    email: Mapped[str] = mapped_column(String(512), unique=True)
    name: Mapped[str | None] = mapped_column(String(150))
    pii_hash: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="1")
    extra_json: Mapped[dict[str, object] | None] = mapped_column(JSON)


    subscription_topics: Mapped[list[str] | None] = mapped_column(JSON)

    opt_in_confirmed: Mapped[bool] = mapped_column(Boolean, server_default="0")
    opt_in_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    opt_in_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


    unsubscribe_token: Mapped[str | None] = mapped_column(String(64), unique=True)
    unsubscribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


    emails_sent: Mapped[int] = mapped_column(server_default="0")
    emails_opened: Mapped[int] = mapped_column(server_default="0")
    emails_clicked: Mapped[int] = mapped_column(server_default="0")
    last_email_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    subscribed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
