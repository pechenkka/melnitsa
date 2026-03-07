from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import SLAPolicy, OperatorMacro

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType

def list_sla_policies(
    session: Session,
    is_active: bool | None = None,
) -> list[SLAPolicy]:
    stmt = select(SLAPolicy)

    if is_active is not None:
        stmt = stmt.where(SLAPolicy.is_active == is_active)

    stmt = stmt.order_by(SLAPolicy.name)

    return list(session.scalars(stmt).all())

def create_sla_policy(
    session: Session,
    name: str,
    description: str | None,
    applies_to_types: list[str],
    applies_to_priorities: list[str],
    first_response_minutes: int,
    resolution_minutes: int,
    business_hours_only: bool,
    business_hours: dict | None,
) -> SLAPolicy:
    policy = SLAPolicy(
        name=name,
        description=description,
        applies_to_types=applies_to_types,
        applies_to_priorities=applies_to_priorities,
        first_response_minutes=first_response_minutes,
        resolution_minutes=resolution_minutes,
        business_hours_only=business_hours_only,
        business_hours=business_hours,
        is_active=True,
        created_at=datetime.utcnow(),
    )

    session.add(policy)
    session.commit()
    session.refresh(policy)

    return policy

def update_sla_policy(
    session: Session,
    policy_id: int,
    description: str | None = None,
    applies_to_types: list[str] | None = None,
    applies_to_priorities: list[str] | None = None,
    first_response_minutes: int | None = None,
    resolution_minutes: int | None = None,
    business_hours_only: bool | None = None,
    business_hours: dict | None = None,
    is_active: bool | None = None,
) -> SLAPolicy:
    policy = session.get(SLAPolicy, policy_id)
    if not policy:
        raise ValueError(f"SLA policy {policy_id} not found")

    if description is not None:
        policy.description = description
    if applies_to_types is not None:
        policy.applies_to_types = applies_to_types
    if applies_to_priorities is not None:
        policy.applies_to_priorities = applies_to_priorities
    if first_response_minutes is not None:
        policy.first_response_minutes = first_response_minutes
    if resolution_minutes is not None:
        policy.resolution_minutes = resolution_minutes
    if business_hours_only is not None:
        policy.business_hours_only = business_hours_only
    if business_hours is not None:
        policy.business_hours = business_hours
    if is_active is not None:
        policy.is_active = is_active

    session.commit()
    session.refresh(policy)

    return policy

def list_macros(
    session: Session,
    current_user: AdminUserType,
    category: str | None = None,
) -> list[OperatorMacro]:
    stmt = select(OperatorMacro).where(
        (OperatorMacro.created_by == current_user.id) | (OperatorMacro.is_shared == True)
    )

    if category:
        stmt = stmt.where(OperatorMacro.category == category)

    stmt = stmt.order_by(OperatorMacro.name)

    return list(session.scalars(stmt).all())

def create_macro(
    session: Session,
    name: str,
    category: str,
    actions: dict,
    current_user: AdminUserType,
    is_shared: bool = True,
) -> OperatorMacro:
    macro = OperatorMacro(
        name=name,
        category=category,
        actions=actions,
        created_by=current_user.id,
        is_shared=is_shared,
        created_at=datetime.utcnow(),
    )

    session.add(macro)
    session.commit()
    session.refresh(macro)

    return macro

def apply_macro_to_ticket(
    session: Session,
    ticket_id: int,
    macro_id: int,
    current_user: AdminUserType,
):
    from app.db.models import Ticket


    ticket = session.get(Ticket, ticket_id)
    if not ticket:
        raise ValueError(f"Ticket {ticket_id} not found")


    macro = session.get(OperatorMacro, macro_id)
    if not macro:
        raise ValueError(f"Macro {macro_id} not found")


    if macro.created_by != current_user.id and not macro.is_shared:
        raise ValueError("Access denied to this macro")


    actions = macro.actions or {}

    if "set_status" in actions:
        ticket.status = actions["set_status"]

    if "set_priority" in actions:
        ticket.priority = actions["set_priority"]

    if "add_message" in actions:
        from app.db.models import TicketMessage

        message = TicketMessage(
            ticket_id=ticket.id,
            author_type="admin",
            author_id=current_user.id,
            author_name=current_user.username,
            message=actions["add_message"],
            is_internal=actions.get("message_is_internal", False),
            created_at=datetime.utcnow(),
        )
        session.add(message)

    session.commit()
    session.refresh(ticket)

    return ticket
