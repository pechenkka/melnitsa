from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.leads import Lead, LeadEvent
from app.db.models.audit import AuditLog
from app.db.models.admin_role import AdminPermission

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_dashboard"], prefix="/admin/api")

@router.get("/dashboard")
async def get_admin_dashboard(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.DASHBOARD_READ)),
) -> dict:
    try:
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)

        total_leads = db.query(func.count(Lead.id)).scalar() or 0
        total_events = db.query(func.count(LeadEvent.id)).scalar() or 0
        leads_this_week = (
            db.query(func.count(Lead.id)).filter(Lead.created_at >= week_ago).scalar() or 0
        )
        events_this_week = (
            db.query(func.count(LeadEvent.id)).filter(LeadEvent.created_at >= week_ago).scalar() or 0
        )

        recent_audits = (
            db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(10).all()
        )

        audit_items = [
            {
                "id": log.id,
                "admin_id": log.admin_id,
                "action": log.action,
                "entity": log.entity,
                "entity_id": log.entity_id,
                "description": log.description,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_audits
        ]

        return {
            "ok": True,
            "dashboard": {
                "current_user": {
                    "id": admin_user.id,
                    "username": admin_user.username,
                    "is_superuser": admin_user.is_superuser,
                },
                "totals": {
                    "leads": total_leads,
                    "events": total_events,
                },
                "this_week": {
                    "leads": leads_this_week,
                    "events": events_this_week,
                },
                "recent_activity": audit_items,
                "timestamp": now.isoformat(),
            },
        }

    except Exception:
        logger.exception("Failed to get admin dashboard")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get dashboard",
        )

@router.get("/stats/leads")
async def get_leads_statistics(
    request: Request,
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.STATS_READ)),
) -> dict:
    try:
        now = datetime.now(timezone.utc)
        start_date = now - timedelta(days=days)

        total = db.query(func.count(Lead.id)).scalar() or 0
        recent = (
            db.query(func.count(Lead.id)).filter(Lead.created_at >= start_date).scalar() or 0
        )

        by_source = (
            db.query(Lead.source, func.count(Lead.id))
            .filter(Lead.created_at >= start_date)
            .group_by(Lead.source)
            .all()
        )

        sources = [{"source": src or "unknown", "count": count} for src, count in by_source]

        total_events = db.query(func.count(LeadEvent.id)).scalar() or 0
        recent_events = (
            db.query(func.count(LeadEvent.id))
            .filter(LeadEvent.created_at >= start_date)
            .scalar() or 0
        )

        return {
            "ok": True,
            "stats": {
                "total_leads": total,
                f"leads_{days}d": recent,
                "by_source": sources,
                "total_events": total_events,
                f"events_{days}d": recent_events,
                "avg_events_per_lead": (round(total_events / total, 2) if total > 0 else 0),
                "period_days": days,
            },
        }

    except Exception:
        logger.exception("Failed to get leads statistics")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get leads statistics",
        )

@router.get("/stats/system")
async def get_system_statistics(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)

        total_logs = db.query(func.count(AuditLog.id)).scalar() or 0
        week_logs = (
            db.query(func.count(AuditLog.id))
            .filter(AuditLog.created_at >= week_ago)
            .scalar() or 0
        )

        common_actions = (
            db.query(AuditLog.action, func.count(AuditLog.id))
            .filter(AuditLog.created_at >= week_ago)
            .group_by(AuditLog.action)
            .order_by(func.count(AuditLog.id).desc())
            .limit(5)
            .all()
        )

        actions = [{"action": action, "count": count} for action, count in common_actions]

        return {
            "ok": True,
            "stats": {
                "total_audit_logs": total_logs,
                "audit_logs_week": week_logs,
                "top_actions": actions,
            },
        }

    except Exception:
        logger.exception("Failed to get system statistics")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get system statistics",
        )
