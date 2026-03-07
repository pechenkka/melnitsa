from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.admin.context import get_current_admin_user
from app.db.models import AdminUser
from app.db.session import get_db
from app.tickets import service, sla_service
from app.tickets.schemas import (
    OperatorMacroCreateRequest,
    OperatorMacroResponse,
    SLAPolicyCreateRequest,
    SLAPolicyResponse,
    SLAPolicyUpdateRequest,
    TicketAssignRequest,
    TicketCreateRequest,
    TicketDetailResponse,
    TicketListResponse,
    TicketMessageCreateRequest,
    TicketMessageResponse,
    TicketResponse,
    TicketStatusChangeRequest,
    TicketUpdateRequest,
)

router = APIRouter(prefix="/api/admin/tickets", tags=["tickets"])
sla_router = APIRouter(prefix="/api/admin/sla-policies", tags=["sla"])
macro_router = APIRouter(prefix="/api/admin/macros", tags=["macros"])
queue_router = APIRouter(prefix="/api/admin/queues", tags=["queues"])


SessionDep = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[AdminUser, Depends(get_current_admin_user)]

@router.post("/", response_model=TicketResponse, status_code=201)
def create_ticket(
    data: TicketCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.create")),
):
    ticket = service.create_ticket(session, data, current_user)
    return ticket

@router.get("/", response_model=TicketListResponse)
def list_tickets(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.view")),
    status: str | None = Query(None, description="Filter by status"),
    assigned_to: int | None = Query(None, description="Filter by assigned operator"),
    type: str | None = Query(None, description="Filter by ticket type"),
    priority: str | None = Query(None, description="Filter by priority"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=100, description="Items per page"),
):
    tickets, total = service.list_tickets(
        session,
        current_user,
        status=status,
        assigned_to=assigned_to,
        type=type,
        priority=priority,
        page=page,
        page_size=page_size,
    )

    return TicketListResponse(
        items=tickets,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/{ticket_id}", response_model=TicketDetailResponse)
def get_ticket(
    ticket_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.view")),
):
    ticket = service.get_ticket(session, ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket

@router.patch("/{ticket_id}", response_model=TicketResponse)
def update_ticket(
    ticket_id: int,
    data: TicketUpdateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.update")),
):
    ticket = service.update_ticket(session, ticket_id, data, current_user)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket

@router.delete("/{ticket_id}", status_code=204)
def delete_ticket(
    ticket_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.delete")),
):
    success = service.delete_ticket(session, ticket_id)
    if not success:
        raise HTTPException(status_code=404, detail="Ticket not found")

@router.post("/{ticket_id}/assign", response_model=TicketResponse)
def assign_ticket(
    ticket_id: int,
    data: TicketAssignRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.assign")),
):
    ticket = service.assign_ticket(session, ticket_id, data.operator_id, current_user)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket

@router.post("/{ticket_id}/status", response_model=TicketResponse)
def change_ticket_status(
    ticket_id: int,
    data: TicketStatusChangeRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.update")),
):
    ticket = service.change_ticket_status(session, ticket_id, data, current_user)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return ticket

@router.post("/{ticket_id}/messages", response_model=TicketMessageResponse, status_code=201)
def add_ticket_message(
    ticket_id: int,
    data: TicketMessageCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.update")),
):
    message = service.add_ticket_message(session, ticket_id, data, current_user)
    if not message:
        raise HTTPException(status_code=404, detail="Ticket not found")

    return message

@router.get("/{ticket_id}/messages", response_model=list[TicketMessageResponse])
def get_ticket_messages(
    ticket_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("tickets.view")),
):
    messages = service.get_ticket_messages(session, ticket_id)
    return messages

@queue_router.get("/my", response_model=TicketListResponse)
def get_my_tickets(
    session: SessionDep,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    tickets, total = service.list_tickets(
        session,
        current_user,
        assigned_to=current_user.id,
        page=page,
        page_size=page_size,
    )

    return TicketListResponse(
        items=tickets,
        total=total,
        page=page,
        page_size=page_size,
    )

@queue_router.get("/unassigned", response_model=TicketListResponse)
def get_unassigned_tickets(
    session: SessionDep,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    tickets, total = service.list_tickets(
        session,
        current_user,
        assigned_to=None,
        status="new",
        page=page,
        page_size=page_size,
    )

    return TicketListResponse(
        items=tickets,
        total=total,
        page=page,
        page_size=page_size,
    )

@queue_router.get("/sla-breach", response_model=TicketListResponse)
def get_sla_breach_tickets(
    session: SessionDep,
    current_user: CurrentUser,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    return TicketListResponse(
        items=[],
        total=0,
        page=page,
        page_size=page_size,
    )

@sla_router.get("/", response_model=list[SLAPolicyResponse])
def list_sla_policies(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("sla.view")),
):
    policies = sla_service.list_sla_policies(session)
    return policies

@sla_router.post("/", response_model=SLAPolicyResponse, status_code=201)
def create_sla_policy(
    data: SLAPolicyCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("sla.manage")),
):
    policy = sla_service.create_sla_policy(
        session,
        name=data.name,
        description=data.description,
        applies_to_types=data.applies_to_types,
        applies_to_priorities=data.applies_to_priorities,
        first_response_minutes=data.first_response_minutes,
        resolution_minutes=data.resolution_minutes,
        business_hours_only=data.business_hours_only,
        business_hours=data.business_hours,
    )
    return policy

@sla_router.patch("/{policy_id}", response_model=SLAPolicyResponse)
def update_sla_policy(
    policy_id: int,
    data: SLAPolicyUpdateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("sla.manage")),
):
    try:
        policy = sla_service.update_sla_policy(
            session,
            policy_id,
            description=data.description,
            applies_to_types=data.applies_to_types,
            applies_to_priorities=data.applies_to_priorities,
            first_response_minutes=data.first_response_minutes,
            resolution_minutes=data.resolution_minutes,
            business_hours_only=data.business_hours_only,
            business_hours=data.business_hours,
            is_active=data.is_active,
        )
        return policy
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@macro_router.get("/", response_model=list[OperatorMacroResponse])
def list_macros(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("macros.use")),
):
    macros = sla_service.list_macros(session, current_user)
    return macros

@macro_router.post("/", response_model=OperatorMacroResponse, status_code=201)
def create_macro(
    data: OperatorMacroCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("macros.create")),
):
    macro = sla_service.create_macro(
        session,
        name=data.name,
        category=data.category,
        actions=data.actions,
        current_user=current_user,
        is_shared=data.is_shared,
    )
    return macro

@router.post("/{ticket_id}/apply-macro", response_model=TicketResponse)
def apply_macro(
    ticket_id: int,
    macro_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("macros.use")),
):
    try:
        ticket = sla_service.apply_macro_to_ticket(
            session,
            ticket_id=ticket_id,
            macro_id=macro_id,
            current_user=current_user,
        )
        return ticket
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
