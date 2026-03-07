from __future__ import annotations

import logging
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, field_validator
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_role import AdminPermission
from app.db.models.admin_user import AdminUser
from app.db.models.notification_recipient import NotificationRecipient

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_notification_recipients"], prefix="/admin/api")

class RecipientCreateRequest(BaseModel):
    email: str
    full_name: str | None = None
    is_active: bool = True
    lead_types: list[str] | None = None
    priority: int = 1

    @field_validator("priority")
    @classmethod
    def priority_must_be_positive(cls, v: int) -> int:
        if v < 1:
            raise ValueError("priority must be >= 1")
        return v

class RecipientUpdateRequest(BaseModel):
    email: str | None = None
    full_name: str | None = None
    is_active: bool | None = None
    lead_types: list[str] | None = None
    priority: int | None = None

    @field_validator("priority")
    @classmethod
    def priority_must_be_positive(cls, v: int | None) -> int | None:
        if v is not None and v < 1:
            raise ValueError("priority must be >= 1")
        return v

class RecipientResponse(BaseModel):
    id: int
    email: str
    full_name: str | None
    is_active: bool
    lead_types: list[str] | None
    priority: int
    created_at: datetime
    updated_at: datetime

def _serialize_recipient(r: NotificationRecipient) -> dict:
    return {
        "id": r.id,
        "email": r.email,
        "full_name": r.full_name,
        "is_active": r.is_active,
        "lead_types": r.lead_types,
        "priority": r.priority,
        "created_at": r.created_at.isoformat(),
        "updated_at": r.updated_at.isoformat(),
    }

@router.get("/notification-recipients")
async def list_recipients(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    is_active: bool | None = Query(None),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.NOTIFICATIONS_MANAGE)
    ),
) -> dict:
    try:
        query = db.query(NotificationRecipient)
        if is_active is not None:
            query = query.filter(NotificationRecipient.is_active == is_active)

        total = query.count()
        offset = (page - 1) * per_page
        items = (
            query.order_by(
                NotificationRecipient.priority,
                NotificationRecipient.email,
            )
            .offset(offset)
            .limit(per_page)
            .all()
        )

        return {
            "ok": True,
            "items": [_serialize_recipient(r) for r in items],
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page,
            },
        }

    except Exception:
        logger.exception("Failed to list notification recipients")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list notification recipients",
        )

@router.post("/notification-recipients", status_code=status.HTTP_201_CREATED)
async def create_recipient(
    request: Request,
    body: RecipientCreateRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.NOTIFICATIONS_MANAGE)
    ),
) -> dict:
    try:
        existing = (
            db.query(NotificationRecipient)
            .filter(NotificationRecipient.email == body.email)
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Recipient with email '{body.email}' already exists.",
            )

        recipient = NotificationRecipient(
            email=body.email,
            full_name=body.full_name,
            is_active=body.is_active,
            lead_types=body.lead_types,
            priority=body.priority,
        )
        db.add(recipient)
        db.commit()
        db.refresh(recipient)

        logger.info(
            "Notification recipient created: email=%s priority=%s by admin_id=%s",
            recipient.email,
            recipient.priority,
            admin_user.id,
        )

        return {"ok": True, "item": _serialize_recipient(recipient)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create notification recipient")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create notification recipient",
        )

@router.get("/notification-recipients/{recipient_id}")
async def get_recipient(
    request: Request,
    recipient_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.NOTIFICATIONS_MANAGE)
    ),
) -> dict:
    try:
        recipient = (
            db.query(NotificationRecipient).filter_by(id=recipient_id).first()
        )
        if not recipient:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Recipient not found",
            )

        return {"ok": True, "item": _serialize_recipient(recipient)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get notification recipient")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get notification recipient",
        )

@router.put("/notification-recipients/{recipient_id}")
async def update_recipient(
    request: Request,
    recipient_id: int,
    body: RecipientUpdateRequest,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.NOTIFICATIONS_MANAGE)
    ),
) -> dict:
    try:
        recipient = (
            db.query(NotificationRecipient).filter_by(id=recipient_id).first()
        )
        if not recipient:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Recipient not found",
            )

        if body.email is not None and body.email != recipient.email:
            conflict = (
                db.query(NotificationRecipient)
                .filter(
                    NotificationRecipient.email == body.email,
                    NotificationRecipient.id != recipient_id,
                )
                .first()
            )
            if conflict:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Recipient with email '{body.email}' already exists.",
                )
            recipient.email = body.email

        if body.full_name is not None:
            recipient.full_name = body.full_name
        if body.is_active is not None:
            recipient.is_active = body.is_active
        if body.lead_types is not None:
            recipient.lead_types = body.lead_types
        if body.priority is not None:
            recipient.priority = body.priority

        db.commit()
        db.refresh(recipient)

        logger.info(
            "Notification recipient updated: id=%s by admin_id=%s",
            recipient_id,
            admin_user.id,
        )

        return {"ok": True, "item": _serialize_recipient(recipient)}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update notification recipient")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update notification recipient",
        )

@router.delete("/notification-recipients/{recipient_id}")
async def delete_recipient(
    request: Request,
    recipient_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.NOTIFICATIONS_MANAGE)
    ),
) -> dict:
    try:
        recipient = (
            db.query(NotificationRecipient).filter_by(id=recipient_id).first()
        )
        if not recipient:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Recipient not found",
            )

        db.delete(recipient)
        db.commit()

        logger.info(
            "Notification recipient deleted: id=%s by admin_id=%s",
            recipient_id,
            admin_user.id,
        )

        return {"ok": True, "message": "Recipient deleted successfully"}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete notification recipient")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete notification recipient",
        )
