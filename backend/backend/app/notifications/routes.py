from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.admin.context import get_current_admin_user
from app.db.models import AdminUser
from app.db.session import get_db
from app.notifications import service
from app.notifications.schemas import (
    NotificationListResponse,
    NotificationMarkReadRequest,
    NotificationResponse,
)

router = APIRouter(prefix="/api/admin/notifications", tags=["notifications"])


SessionDep = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[AdminUser, Depends(get_current_admin_user)]

@router.get("/", response_model=NotificationListResponse)
def list_notifications(
    session: SessionDep,
    current_user: CurrentUser,
    is_read: bool | None = Query(None, description="Filter by read status"),
    notification_type: str | None = Query(None, description="Filter by type"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    notifications, total, unread_count = service.get_user_notifications(
        session,
        user_id=current_user.id,
        is_read=is_read,
        notification_type=notification_type,
        page=page,
        page_size=page_size,
    )

    return NotificationListResponse(
        items=notifications,
        total=total,
        unread_count=unread_count,
        page=page,
        page_size=page_size,
    )

@router.get("/unread-count")
def get_unread_count(
    session: SessionDep,
    current_user: CurrentUser,
):
    _, _, unread_count = service.get_user_notifications(
        session,
        user_id=current_user.id,
        is_read=False,
        page=1,
        page_size=1,
    )

    return {"unread_count": unread_count}

@router.get("/{notification_id}", response_model=NotificationResponse)
def get_notification(
    notification_id: int,
    session: SessionDep,
    current_user: CurrentUser,
):
    notification = service.get_notification(
        session,
        notification_id=notification_id,
        user_id=current_user.id,
    )

    if not notification:
        raise HTTPException(status_code=404, detail="Notification not found")

    return notification

@router.post("/mark-read", status_code=204)
def mark_notifications_read(
    data: NotificationMarkReadRequest,
    session: SessionDep,
    current_user: CurrentUser,
):
    count = service.mark_as_read(
        session,
        notification_ids=data.notification_ids,
        user_id=current_user.id,
    )

    return {"marked": count}

@router.post("/mark-all-read", status_code=204)
def mark_all_read(
    session: SessionDep,
    current_user: CurrentUser,
):
    count = service.mark_all_as_read(
        session,
        user_id=current_user.id,
    )

    return {"marked": count}

@router.delete("/{notification_id}", status_code=204)
def delete_notification(
    notification_id: int,
    session: SessionDep,
    current_user: CurrentUser,
):
    deleted = service.delete_notification(
        session,
        notification_id=notification_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(status_code=404, detail="Notification not found")
