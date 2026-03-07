from __future__ import annotations

import secrets
from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    AdminUser,
    SLAPolicy,
    Ticket,
    TicketMessage,
    TicketStatusHistory,
)
from app.tickets.schemas import (
    TicketCreateRequest,
    TicketMessageCreateRequest,
    TicketStatusChangeRequest,
    TicketUpdateRequest,
)

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType

def generate_ticket_number() -> str:
    timestamp = datetime.utcnow().strftime("%Y%m%d")
    random_suffix = secrets.token_hex(3).upper()
    return f"TK-{timestamp}-{random_suffix}"

def select_sla_policy(
    session: Session, ticket_type: str, priority: str
) -> SLAPolicy | None:
    stmt = (
        select(SLAPolicy)
        .where(SLAPolicy.is_active == True)
        .order_by(SLAPolicy.first_response_minutes)
    )
    policies = session.scalars(stmt).all()


    matching = [
        p
        for p in policies
        if (not p.applies_to_types or ticket_type in p.applies_to_types)
        and (not p.applies_to_priorities or priority in p.applies_to_priorities)
    ]

    if not matching:

        default = session.scalar(
            select(SLAPolicy).where(SLAPolicy.name == "default_business_hours")
        )
        return default


    return min(matching, key=lambda p: p.first_response_minutes)

def calculate_sla_due_dates(
    policy: SLAPolicy, created_at: datetime
) -> tuple[datetime, datetime]:
    if policy.business_hours_only:


        first_response_due = created_at + timedelta(
            minutes=policy.first_response_minutes
        )
        resolution_due = created_at + timedelta(minutes=policy.resolution_minutes)
    else:
        first_response_due = created_at + timedelta(
            minutes=policy.first_response_minutes
        )
        resolution_due = created_at + timedelta(minutes=policy.resolution_minutes)

    return first_response_due, resolution_due

def create_ticket(
    session: Session, data: TicketCreateRequest, current_user: AdminUserType | None = None
) -> Ticket:
    ticket_number = generate_ticket_number()


    sla_policy = select_sla_policy(session, data.type, data.priority)


    created_at = datetime.utcnow()
    if sla_policy:
        first_response_due, resolution_due = calculate_sla_due_dates(
            sla_policy, created_at
        )
    else:
        first_response_due = None
        resolution_due = None


    ticket = Ticket(
        ticket_number=ticket_number,
        lead_id=data.lead_id,
        subscriber_id=data.subscriber_id,
        type=data.type,
        priority=data.priority,
        status="new",
        subject=data.subject,
        description=data.description,
        intent_tags=data.intent_tags or [],
        sla_policy_id=sla_policy.id if sla_policy else None,
        first_response_due=first_response_due,
        resolution_due=resolution_due,
        created_at=created_at,
        updated_at=created_at,
    )

    session.add(ticket)
    session.flush()


    history = TicketStatusHistory(
        ticket_id=ticket.id,
        from_status=None,
        to_status="new",
        changed_by=current_user.id if current_user else 0,
        changed_at=created_at,
        reason="Ticket created",
    )
    session.add(history)

    session.commit()
    session.refresh(ticket)

    return ticket

def get_ticket(session: Session, ticket_id: int) -> Ticket | None:
    stmt = (
        select(Ticket)
        .where(Ticket.id == ticket_id)
        .options(
            joinedload(Ticket.messages),
            joinedload(Ticket.status_history),
            joinedload(Ticket.sla_policy),
        )
    )
    return session.scalar(stmt)

def list_tickets(
    session: Session,
    current_user: AdminUserType,
    status: str | None = None,
    assigned_to: int | None = None,
    type: str | None = None,
    priority: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Ticket], int]:
    stmt = select(Ticket)


    if status:
        stmt = stmt.where(Ticket.status == status)
    if assigned_to is not None:
        stmt = stmt.where(Ticket.assigned_to == assigned_to)
    if type:
        stmt = stmt.where(Ticket.type == type)
    if priority:
        stmt = stmt.where(Ticket.priority == priority)

    count_stmt = select(Ticket.id).select_from(stmt.subquery())
    total = len(session.execute(count_stmt).all())


    stmt = stmt.order_by(Ticket.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    tickets = session.scalars(stmt).all()

    return list(tickets), total

def update_ticket(
    session: Session,
    ticket_id: int,
    data: TicketUpdateRequest,
    current_user: AdminUserType,
) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        return None


    old_status = ticket.status


    if data.priority is not None:
        ticket.priority = data.priority
    if data.status is not None:
        ticket.status = data.status
    if data.subject is not None:
        ticket.subject = data.subject
    if data.description is not None:
        ticket.description = data.description
    if data.intent_tags is not None:
        ticket.intent_tags = data.intent_tags

    ticket.updated_at = datetime.utcnow()


    if data.status and data.status != old_status:
        history = TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=old_status,
            to_status=data.status,
            changed_by=current_user.id,
            changed_at=datetime.utcnow(),
        )
        session.add(history)


        if data.status in ("resolved", "closed") and not ticket.resolved_at:
            ticket.resolved_at = datetime.utcnow()


        if data.status == "closed" and not ticket.closed_at:
            ticket.closed_at = datetime.utcnow()

    session.commit()
    session.refresh(ticket)

    return ticket

def assign_ticket(
    session: Session, ticket_id: int, operator_id: int, current_user: AdminUserType
) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        return None

    old_status = ticket.status

    ticket.assigned_to = operator_id
    ticket.assigned_at = datetime.utcnow()
    ticket.updated_at = datetime.utcnow()


    if ticket.status == "new":
        ticket.status = "assigned"

        history = TicketStatusHistory(
            ticket_id=ticket.id,
            from_status=old_status,
            to_status="assigned",
            changed_by=current_user.id,
            changed_at=datetime.utcnow(),
            reason=f"Assigned to operator {operator_id}",
        )
        session.add(history)

    session.commit()
    session.refresh(ticket)

    return ticket

def change_ticket_status(
    session: Session,
    ticket_id: int,
    data: TicketStatusChangeRequest,
    current_user: AdminUserType,
) -> Ticket | None:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        return None

    old_status = ticket.status
    ticket.status = data.new_status
    ticket.updated_at = datetime.utcnow()


    if data.new_status in ("resolved", "closed") and not ticket.resolved_at:
        ticket.resolved_at = datetime.utcnow()
    if data.new_status == "closed" and not ticket.closed_at:
        ticket.closed_at = datetime.utcnow()


    if data.new_status == "waiting":
        ticket.sla_paused_at = datetime.utcnow()
    elif old_status == "waiting" and data.new_status != "waiting":

        if ticket.sla_paused_at:
            paused_duration = datetime.utcnow() - ticket.sla_paused_at
            if ticket.first_response_due:
                ticket.first_response_due += paused_duration
            if ticket.resolution_due:
                ticket.resolution_due += paused_duration
            ticket.sla_paused_at = None


    history = TicketStatusHistory(
        ticket_id=ticket.id,
        from_status=old_status,
        to_status=data.new_status,
        changed_by=current_user.id,
        changed_at=datetime.utcnow(),
        reason=data.reason,
    )
    session.add(history)

    session.commit()
    session.refresh(ticket)

    return ticket

def add_ticket_message(
    session: Session,
    ticket_id: int,
    data: TicketMessageCreateRequest,
    current_user: AdminUserType,
) -> TicketMessage | None:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        return None

    message = TicketMessage(
        ticket_id=ticket_id,
        author_type="operator",
        author_id=current_user.id,
        author_name=current_user.full_name,
        message=data.message,
        is_internal=data.is_internal,
        created_at=datetime.utcnow(),
    )

    session.add(message)


    if not ticket.first_response_at:
        ticket.first_response_at = datetime.utcnow()

    ticket.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(message)

    return message

def get_ticket_messages(session: Session, ticket_id: int) -> list[TicketMessage]:
    stmt = (
        select(TicketMessage)
        .where(TicketMessage.ticket_id == ticket_id)
        .order_by(TicketMessage.created_at)
    )
    return list(session.scalars(stmt).all())

def delete_ticket(session: Session, ticket_id: int) -> bool:
    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        return False

    ticket.status = "closed"
    ticket.closed_at = datetime.utcnow()
    ticket.updated_at = datetime.utcnow()

    session.commit()
    return True
