from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.leads import Lead, LeadEvent, Subscriber
from app.db.models.admin_role import AdminPermission

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_leads"], prefix="/admin/api")

class LeadResponse(BaseModel):
    id: int
    email: str | None
    phone: str | None
    name: str | None
    status: str | None
    direction: str | None
    notes: str | None
    source: str | None
    pii_hash: str | None
    assigned_to: int | None
    assigned_at: datetime | None
    created_at: datetime

class EventResponse(BaseModel):
    id: int
    event_type: str
    lead_id: int | None
    extra_json: dict | None
    created_at: datetime

class SubscriberResponse(BaseModel):
    id: int
    email: str
    name: str | None
    subscribed_at: str

class LeadStatusUpdateRequest(BaseModel):
    status: str

class LeadAssignRequest(BaseModel):
    manager_id: int

class LeadCommentRequest(BaseModel):
    text: str

class LeadCommentResponse(BaseModel):
    id: int
    lead_id: int | None
    type: str
    text: str | None
    created_by: int | None
    created_at: datetime

_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "new": {"in_progress"},
    "in_progress": {"done", "rejected", "waiting"},
    "waiting": {"in_progress"},
}

def _validate_lead_transition(current: str | None, target: str) -> None:
    current_key = (current or "").lower()
    target_key = target.lower()
    allowed = _ALLOWED_TRANSITIONS.get(current_key, set())
    if target_key not in allowed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Transition from '{current_key}' to '{target_key}' is not allowed.",
        )

def _serialize_lead(lead: Lead) -> dict:
    return {
        "id": lead.id,
        "email": lead.email,
        "phone": lead.phone,
        "name": lead.name,
        "status": lead.status,
        "direction": lead.direction,
        "notes": lead.notes,
        "source": lead.source,
        "pii_hash": lead.pii_hash,
        "assigned_to": lead.assigned_to,
        "assigned_at": lead.assigned_at.isoformat() if lead.assigned_at else None,
        "created_at": lead.created_at.isoformat(),
    }

def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt

@router.get("/leads")
async def list_leads(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status_filter: str | None = Query(None, alias="status"),
    assigned_to: str | None = Query(None),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_READ)),
) -> dict:
    try:
        query = db.query(Lead)

        if status_filter is not None:
            query = query.filter(Lead.status == status_filter)

        if assigned_to is not None:
            if assigned_to.lower() == "me":
                query = query.filter(Lead.assigned_to == admin_user.id)
            else:
                try:
                    assigned_to_id = int(assigned_to)
                    query = query.filter(Lead.assigned_to == assigned_to_id)
                except ValueError:
                    raise HTTPException(
                        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                        detail="assigned_to must be an integer or 'me'.",
                    )

        if date_from is not None:
            query = query.filter(Lead.created_at >= _ensure_utc(date_from))

        if date_to is not None:
            query = query.filter(Lead.created_at <= _ensure_utc(date_to))

        total = query.count()
        offset = (page - 1) * per_page
        leads = (
            query.order_by(desc(Lead.created_at))
            .offset(offset)
            .limit(per_page)
            .all()
        )

        return {
            "ok": True,
            "items": [_serialize_lead(lead) for lead in leads],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page,
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to list leads")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list leads",
        )

@router.get("/leads/{lead_id}")
async def get_lead(
    request: Request,
    lead_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_READ)),
) -> dict:
    try:
        lead = db.query(Lead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Lead not found",
            )

        events = db.query(LeadEvent).filter_by(lead_id=lead_id).all()

        item = _serialize_lead(lead)
        item["events"] = [
            {
                "id": event.id,
                "event_type": event.event_type,
                "description": event.description,
                "extra_json": event.extra_json,
                "created_by": event.created_by,
                "created_at": event.created_at.isoformat(),
            }
            for event in events
        ]

        return {"ok": True, "item": item}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get lead")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get lead",
        )

@router.patch("/leads/{lead_id}/status")
async def update_lead_status(
    request: Request,
    lead_id: int,
    body: LeadStatusUpdateRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_UPDATE)),
) -> dict:
    try:
        lead = db.query(Lead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Lead not found",
            )

        _validate_lead_transition(lead.status, body.status)

        lead.status = body.status
        db.commit()
        db.refresh(lead)

        logger.info(
            "Lead status updated: id=%s status=%s by admin_id=%s",
            lead_id,
            body.status,
            admin_user.id,
        )

        return {"ok": True, "item": _serialize_lead(lead)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update lead status")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update lead status",
        )

@router.patch("/leads/{lead_id}/assign")
async def assign_lead(
    request: Request,
    lead_id: int,
    body: LeadAssignRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_UPDATE)),
) -> dict:
    try:
        lead = db.query(Lead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Lead not found",
            )

        manager = db.query(AdminUser).filter_by(id=body.manager_id).first()
        if not manager:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Admin user with id={body.manager_id} not found.",
            )

        lead.assigned_to = manager.id
        lead.assigned_at = datetime.now(tz=timezone.utc)
        db.commit()
        db.refresh(lead)

        logger.info(
            "Lead assigned: id=%s assigned_to=%s by admin_id=%s",
            lead_id,
            manager.id,
            admin_user.id,
        )

        return {"ok": True, "item": _serialize_lead(lead)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to assign lead")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to assign lead",
        )

@router.post("/leads/{lead_id}/comments", status_code=status.HTTP_201_CREATED)
async def add_lead_comment(
    request: Request,
    lead_id: int,
    body: LeadCommentRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_UPDATE)),
) -> dict:
    try:
        lead = db.query(Lead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Lead not found",
            )

        event = LeadEvent(
            lead_id=lead_id,
            event_type="comment",
            description=body.text,
            created_by=admin_user.id,
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        logger.info(
            "Lead comment added: lead_id=%s event_id=%s by admin_id=%s",
            lead_id,
            event.id,
            admin_user.id,
        )

        return {
            "ok": True,
            "item": {
                "id": event.id,
                "lead_id": event.lead_id,
                "type": event.event_type,
                "text": event.description,
                "created_by": event.created_by,
                "created_at": event.created_at.isoformat(),
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to add lead comment")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to add lead comment",
        )

@router.delete("/leads/{lead_id}")
async def delete_lead(
    request: Request,
    lead_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.LEADS_DELETE)),
) -> dict:
    try:
        lead = db.query(Lead).filter_by(id=lead_id).first()
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Lead not found",
            )


        db.query(LeadEvent).filter_by(lead_id=lead_id).delete()

        db.delete(lead)
        db.commit()

        logger.info("Lead deleted: %s by admin_id=%s", lead_id, admin_user.id)

        return {
            "ok": True,
            "message": "Lead deleted successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete lead")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete lead",
        )

@router.get("/events")
async def list_events(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.EVENTS_READ)),
) -> dict:
    try:

        total = db.query(LeadEvent).count()


        offset = (page - 1) * per_page
        events = (
            db.query(LeadEvent)
            .order_by(desc(LeadEvent.created_at))
            .offset(offset)
            .limit(per_page)
            .all()
        )

        items = [
            {
                "id": event.id,
                "event_type": event.event_type,
                "lead_id": event.lead_id,
                "extra_json": event.extra_json,
                "created_at": event.created_at.isoformat(),
            }
            for event in events
        ]

        return {
            "ok": True,
            "items": items,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page,
            },
        }

    except Exception:
        logger.exception("Failed to list events")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list events",
        )

@router.get("/events/{event_id}")
async def get_event(
    request: Request,
    event_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.EVENTS_READ)),
) -> dict:
    try:
        event = db.query(LeadEvent).filter_by(id=event_id).first()
        if not event:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Event not found",
            )

        return {
            "ok": True,
            "item": {
                "id": event.id,
                "event_type": event.event_type,
                "lead_id": event.lead_id,
                "extra_json": event.extra_json,
                "created_at": event.created_at.isoformat(),
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get event")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get event",
        )

@router.delete("/events/{event_id}")
async def delete_event(
    request: Request,
    event_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.EVENTS_DELETE)),
) -> dict:
    try:
        event = db.query(LeadEvent).filter_by(id=event_id).first()
        if not event:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Event not found",
            )

        db.delete(event)
        db.commit()

        logger.info("Event deleted: %s by admin_id=%s", event_id, admin_user.id)

        return {
            "ok": True,
            "message": "Event deleted successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete event")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete event",
        )

@router.get("/subscribers")
async def list_subscribers(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.SUBSCRIBERS_READ)
    ),
) -> dict:
    try:
        query = db.query(Subscriber)
        if is_active is not None:
            query = query.filter(Subscriber.is_active == is_active)
        total = query.count()

        offset = (page - 1) * per_page
        subscribers = (
            query.order_by(desc(Subscriber.subscribed_at))
            .offset(offset)
            .limit(per_page)
            .all()
        )

        items = [
            {
                "id": sub.id,
                "email": sub.email,
                "name": sub.name,
                "is_active": sub.is_active,
                "subscribed_at": sub.subscribed_at.isoformat(),
            }
            for sub in subscribers
        ]

        return {
            "ok": True,
            "items": items,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page,
            },
        }

    except Exception:
        logger.exception("Failed to list subscribers")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list subscribers",
        )

@router.get("/subscribers/{subscriber_id}")
async def get_subscriber(
    request: Request,
    subscriber_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.SUBSCRIBERS_READ)
    ),
) -> dict:
    try:
        subscriber = db.query(Subscriber).filter_by(id=subscriber_id).first()
        if not subscriber:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Subscriber not found",
            )

        return {
            "ok": True,
            "item": {
                "id": subscriber.id,
                "email": subscriber.email,
                "name": subscriber.name,
                "is_active": subscriber.is_active,
                "subscribed_at": subscriber.subscribed_at.isoformat(),
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get subscriber")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get subscriber",
        )

@router.put("/subscribers/{subscriber_id}/status")
async def update_subscriber_status(
    request: Request,
    subscriber_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.SUBSCRIBERS_UPDATE)
    ),
) -> dict:
    try:
        subscriber = db.query(Subscriber).filter_by(id=subscriber_id).first()
        if not subscriber:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Subscriber not found",
            )

        subscriber.is_active = not subscriber.is_active
        db.commit()
        db.refresh(subscriber)

        logger.info(
            "Subscriber status updated: id=%s active=%s by admin_id=%s",
            subscriber_id,
            subscriber.is_active,
            admin_user.id,
        )

        return {
            "ok": True,
            "item": {
                "id": subscriber.id,
                "email": subscriber.email,
                "is_active": subscriber.is_active,
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update subscriber status")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update subscriber status",
        )

@router.delete("/subscribers/{subscriber_id}")
async def delete_subscriber(
    request: Request,
    subscriber_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.SUBSCRIBERS_DELETE)
    ),
) -> dict:
    try:
        subscriber = db.query(Subscriber).filter_by(id=subscriber_id).first()
        if not subscriber:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Subscriber not found",
            )

        db.delete(subscriber)
        db.commit()

        logger.info(
            "Subscriber deleted: %s by admin_id=%s", subscriber_id, admin_user.id
        )

        return {
            "ok": True,
            "message": "Subscriber deleted successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete subscriber")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete subscriber",
        )
