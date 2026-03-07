from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db.models import AdminNotification

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType

def create_notification(
    session: Session,
    recipient_id: int,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "info",
    related_entity_type: str | None = None,
    related_entity_id: int | None = None,
    action_url: str | None = None,
) -> AdminNotification:
    notification = AdminNotification(
        recipient_id=recipient_id,
        notification_type=notification_type,
        title=title,
        message=message,
        severity=severity,
        related_entity_type=related_entity_type,
        related_entity_id=related_entity_id,
        action_url=action_url,
        is_read=False,
        created_at=datetime.utcnow(),
    )

    session.add(notification)
    session.commit()
    session.refresh(notification)

    return notification

def get_user_notifications(
    session: Session,
    user_id: int,
    is_read: bool | None = None,
    notification_type: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[AdminNotification], int, int]:
    stmt = select(AdminNotification).where(AdminNotification.recipient_id == user_id)

    if is_read is not None:
        stmt = stmt.where(AdminNotification.is_read == is_read)
    if notification_type:
        stmt = stmt.where(AdminNotification.notification_type == notification_type)


    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = session.scalar(count_stmt) or 0


    unread_stmt = select(func.count()).where(
        AdminNotification.recipient_id == user_id,
        AdminNotification.is_read == False,
    )
    unread_count = session.scalar(unread_stmt) or 0


    stmt = stmt.order_by(AdminNotification.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    notifications = list(session.scalars(stmt).all())

    return notifications, total, unread_count

def mark_as_read(
    session: Session,
    notification_ids: list[int],
    user_id: int,
) -> int:
    stmt = select(AdminNotification).where(
        AdminNotification.id.in_(notification_ids),
        AdminNotification.recipient_id == user_id,
        AdminNotification.is_read == False,
    )

    notifications = list(session.scalars(stmt).all())

    now = datetime.utcnow()
    for notification in notifications:
        notification.is_read = True
        notification.read_at = now

    session.commit()

    return len(notifications)

def mark_all_as_read(
    session: Session,
    user_id: int,
) -> int:
    stmt = select(AdminNotification).where(
        AdminNotification.recipient_id == user_id,
        AdminNotification.is_read == False,
    )

    notifications = list(session.scalars(stmt).all())

    now = datetime.utcnow()
    for notification in notifications:
        notification.is_read = True
        notification.read_at = now

    session.commit()

    return len(notifications)

def delete_notification(
    session: Session,
    notification_id: int,
    user_id: int,
) -> bool:
    stmt = select(AdminNotification).where(
        AdminNotification.id == notification_id,
        AdminNotification.recipient_id == user_id,
    )

    notification = session.scalar(stmt)
    if not notification:
        return False

    session.delete(notification)
    session.commit()

    return True

def get_notification(
    session: Session,
    notification_id: int,
    user_id: int,
) -> AdminNotification | None:
    stmt = select(AdminNotification).where(
        AdminNotification.id == notification_id,
        AdminNotification.recipient_id == user_id,
    )

    return session.scalar(stmt)

def notify_new_lead(
    session: Session,
    lead_id: int,
    lead_name: str,
    recipient_id: int,
) -> AdminNotification:
    return create_notification(
        session=session,
        recipient_id=recipient_id,
        notification_type="new_lead",
        title="Новая заявка",
        message=f"Получена новая заявка от {lead_name or 'клиента'}",
        severity="info",
        related_entity_type="lead",
        related_entity_id=lead_id,
        action_url=f"/admin/leads/{lead_id}",
    )
