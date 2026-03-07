from __future__ import annotations

import csv
import io
import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.leads import Lead, Subscriber
from app.db.models.audit import AuditLog
from app.db.models.admin_role import AdminPermission

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_export_audit"], prefix="/admin/api")

@router.get("/audit")
async def list_audit_logs(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    action: str | None = Query(None),
    entity: str | None = Query(None),
    admin_id: int | None = Query(None),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.AUDIT_READ)),
) -> dict:
    try:

        query = db.query(AuditLog)


        if action:
            query = query.filter(AuditLog.action == action)
        if entity:
            query = query.filter(AuditLog.entity == entity)
        if admin_id:
            query = query.filter(AuditLog.admin_id == admin_id)


        total = query.count()


        offset = (page - 1) * per_page
        logs = (
            query.order_by(desc(AuditLog.created_at))
            .offset(offset)
            .limit(per_page)
            .all()
        )

        items = [
            {
                "id": log.id,
                "admin_id": log.admin_id,
                "action": log.action,
                "entity": log.entity,
                "entity_id": log.entity_id,
                "description": log.description,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "created_at": log.created_at.isoformat(),
            }
            for log in logs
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
        logger.exception("Failed to list audit logs")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list audit logs",
        )

@router.get("/audit/{log_id}")
async def get_audit_log(
    request: Request,
    log_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.AUDIT_READ)),
) -> dict:
    try:
        log = db.query(AuditLog).filter_by(id=log_id).first()
        if not log:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Audit log not found",
            )

        return {
            "ok": True,
            "item": {
                "id": log.id,
                "admin_id": log.admin_id,
                "action": log.action,
                "entity": log.entity,
                "entity_id": log.entity_id,
                "description": log.description,
                "ip_address": log.ip_address,
                "user_agent": log.user_agent,
                "meta_json": log.meta_json,
                "created_at": log.created_at.isoformat(),
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get audit log")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get audit log",
        )

_EXPORT_BATCH_SIZE = 1000
_EXPORT_MAX_ROWS = 100_000

@router.get("/export/subscribers")
async def export_subscribers_csv(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(
        require_permission(AdminPermission.SUBSCRIBERS_EXPORT)
    ),
) -> StreamingResponse:
    try:

        def _generate():

            yield "\ufeff"
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["ID", "Email", "Name", "Active", "Subscribed At"])
            yield output.getvalue()

            offset = 0
            total = 0
            try:
                while total < _EXPORT_MAX_ROWS:
                    batch = (
                        db.query(Subscriber)
                        .order_by(Subscriber.subscribed_at.desc())
                        .offset(offset)
                        .limit(_EXPORT_BATCH_SIZE)
                        .all()
                    )
                    if not batch:
                        break
                    output = io.StringIO()
                    writer = csv.writer(output)
                    for sub in batch:
                        writer.writerow(
                            [
                                sub.id,
                                sub.email,
                                sub.name or "",
                                "yes" if sub.is_active else "no",
                                sub.subscribed_at.isoformat(),
                            ]
                        )
                    yield output.getvalue()
                    offset += _EXPORT_BATCH_SIZE
                    total += len(batch)
                    if len(batch) < _EXPORT_BATCH_SIZE:
                        break
            except Exception:
                logger.exception("Error during subscribers CSV streaming")

        logger.info("Subscribers CSV export started by admin_id=%s", admin_user.id)

        return StreamingResponse(
            _generate(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=subscribers.csv"},
        )

    except Exception:
        logger.exception("Failed to export subscribers")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to export subscribers",
        )

@router.get("/export/leads")
async def export_leads_csv(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.EXPORT_CSV)),
) -> StreamingResponse:
    try:

        def _generate():
            yield "\ufeff"
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["ID", "Source", "Direction", "PII Hash", "Created At"])
            yield output.getvalue()

            offset = 0
            total = 0
            try:
                while total < _EXPORT_MAX_ROWS:
                    batch = (
                        db.query(Lead)
                        .order_by(Lead.created_at.desc())
                        .offset(offset)
                        .limit(_EXPORT_BATCH_SIZE)
                        .all()
                    )
                    if not batch:
                        break
                    output = io.StringIO()
                    writer = csv.writer(output)
                    for lead in batch:
                        writer.writerow(
                            [
                                lead.id,
                                lead.source or "",
                                lead.direction or "",
                                lead.pii_hash,
                                lead.created_at.isoformat(),
                            ]
                        )
                    yield output.getvalue()
                    offset += _EXPORT_BATCH_SIZE
                    total += len(batch)
                    if len(batch) < _EXPORT_BATCH_SIZE:
                        break
            except Exception:
                logger.exception("Error during leads CSV streaming")

        logger.info("Leads CSV export started by admin_id=%s", admin_user.id)

        return StreamingResponse(
            _generate(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=leads_export.csv"},
        )

    except Exception:
        logger.exception("Failed to export leads")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to export leads",
        )

@router.get("/export/audit")
async def export_audit_logs_csv(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.AUDIT_READ)),
) -> StreamingResponse:
    try:

        def _generate():
            yield "\ufeff"
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(
                [
                    "ID",
                    "Admin ID",
                    "Action",
                    "Entity",
                    "Entity ID",
                    "Description",
                    "IP Address",
                    "User Agent",
                    "Created At",
                ]
            )
            yield output.getvalue()

            offset = 0
            total = 0
            try:
                while total < _EXPORT_MAX_ROWS:
                    batch = (
                        db.query(AuditLog)
                        .order_by(desc(AuditLog.created_at))
                        .offset(offset)
                        .limit(_EXPORT_BATCH_SIZE)
                        .all()
                    )
                    if not batch:
                        break
                    output = io.StringIO()
                    writer = csv.writer(output)
                    for log in batch:
                        writer.writerow(
                            [
                                log.id,
                                log.admin_id or "",
                                log.action,
                                log.entity,
                                log.entity_id or "",
                                log.description or "",
                                log.ip_address or "",
                                log.user_agent or "",
                                log.created_at.isoformat(),
                            ]
                        )
                    yield output.getvalue()
                    offset += _EXPORT_BATCH_SIZE
                    total += len(batch)
                    if len(batch) < _EXPORT_BATCH_SIZE:
                        break
            except Exception:
                logger.exception("Error during audit logs CSV streaming")

        logger.info("Audit logs CSV export started by admin_id=%s", admin_user.id)

        return StreamingResponse(
            _generate(),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=audit_logs.csv"},
        )

    except Exception:
        logger.exception("Failed to export audit logs")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to export audit logs",
        )
