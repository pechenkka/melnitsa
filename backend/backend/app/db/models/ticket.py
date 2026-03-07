from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser
    from app.db.models.leads import Lead, Subscriber

class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_number: Mapped[str] = mapped_column(String(20), unique=True, index=True)


    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), index=True)
    subscriber_id: Mapped[int | None] = mapped_column(ForeignKey("subscribers.id"))


    type: Mapped[str] = mapped_column(
        String(50), index=True
    )
    priority: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(
        String(30), index=True
    )


    subject: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)


    intent_tags: Mapped[list[str] | None] = mapped_column(JSONB, default=list)


    assigned_to: Mapped[int | None] = mapped_column(
        ForeignKey("admin_users.id"), index=True
    )
    assigned_at: Mapped[datetime | None]


    sla_policy_id: Mapped[int | None] = mapped_column(ForeignKey("sla_policies.id"))
    first_response_due: Mapped[datetime | None]
    first_response_at: Mapped[datetime | None]
    resolution_due: Mapped[datetime | None]
    resolved_at: Mapped[datetime | None]
    sla_paused_at: Mapped[datetime | None]


    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )
    closed_at: Mapped[datetime | None]


    messages: Mapped[list["TicketMessage"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )
    status_history: Mapped[list["TicketStatusHistory"]] = relationship(
        back_populates="ticket", cascade="all, delete-orphan"
    )
    sla_policy: Mapped["SLAPolicy | None"] = relationship()
    assigned_operator: Mapped["AdminUser | None"] = relationship(
        foreign_keys=[assigned_to]
    )

    __table_args__ = (
        Index("idx_tickets_status_priority", "status", "priority"),
        Index("idx_tickets_assigned_status", "assigned_to", "status"),
        Index(
            "idx_tickets_first_response_breach",
            "first_response_due",
            postgresql_where="first_response_at IS NULL",
        ),
    )

    def __repr__(self) -> str:
        return f"<Ticket {self.ticket_number} [{self.status}]>"

class TicketMessage(Base):
    __tablename__ = "ticket_messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)


    author_type: Mapped[str] = mapped_column(
        String(20)
    )
    author_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"))
    author_name: Mapped[str | None] = mapped_column(String(150))


    message: Mapped[str] = mapped_column(Text)
    is_internal: Mapped[bool] = mapped_column(
        default=False
    )


    attachments: Mapped[dict | None] = mapped_column(JSONB)

    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )


    ticket: Mapped["Ticket"] = relationship(back_populates="messages")
    author: Mapped["AdminUser | None"] = relationship()

    def __repr__(self) -> str:
        return f"<TicketMessage {self.id} by {self.author_type}>"

class TicketStatusHistory(Base):
    __tablename__ = "ticket_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("tickets.id"), index=True)

    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30))

    changed_by: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    changed_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )

    reason: Mapped[str | None] = mapped_column(String(500))


    ticket: Mapped["Ticket"] = relationship(back_populates="status_history")
    changed_by_user: Mapped["AdminUser"] = relationship()

    def __repr__(self) -> str:
        return f"<TicketStatusHistory {self.from_status} -> {self.to_status}>"

class SLAPolicy(Base):
    __tablename__ = "sla_policies"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str | None] = mapped_column(Text)


    applies_to_types: Mapped[list[str] | None] = mapped_column(
        JSONB, default=list
    )
    applies_to_priorities: Mapped[list[str] | None] = mapped_column(
        JSONB, default=list
    )


    first_response_minutes: Mapped[int] = mapped_column(default=60)
    resolution_minutes: Mapped[int] = mapped_column(default=1440)


    business_hours_only: Mapped[bool] = mapped_column(default=False)
    business_hours: Mapped[dict | None] = mapped_column(
        JSONB
    )

    is_active: Mapped[bool] = mapped_column(default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )

    def __repr__(self) -> str:
        return f"<SLAPolicy {self.name}>"

class OperatorMacro(Base):
    __tablename__ = "operator_macros"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(
        String(50)
    )


    actions: Mapped[dict] = mapped_column(JSONB)

    created_by: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    is_shared: Mapped[bool] = mapped_column(default=True)

    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


    creator: Mapped["AdminUser"] = relationship()

    def __repr__(self) -> str:
        return f"<OperatorMacro {self.name}>"
