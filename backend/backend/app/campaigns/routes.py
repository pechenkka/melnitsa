from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.admin.context import get_current_admin_user
from app.db.models import AdminUser
from app.db.session import get_db
from app.campaigns import service
from app.campaigns.schemas import (
    CampaignCreateRequest,
    CampaignListResponse,
    CampaignResponse,
    CampaignSendRequest,
    CampaignStatsResponse,
    CampaignUpdateRequest,
)

router = APIRouter(prefix="/api/admin/campaigns", tags=["campaigns"])


SessionDep = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[AdminUser, Depends(get_current_admin_user)]

@router.post("/", response_model=CampaignResponse, status_code=201)
def create_campaign(
    data: CampaignCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.create")),
):
    campaign = service.create_campaign(
        session,
        name=data.name,
        subject=data.subject,
        body_html=data.body_html,
        current_user=current_user,
        body_text=data.body_text,
        topic_filter=data.topic_filter,
        send_at=data.send_at,
    )

    return campaign

@router.get("/", response_model=CampaignListResponse)
def list_campaigns(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.view")),
    status: str | None = Query(None, description="Filter by status"),
    created_by: int | None = Query(None, description="Filter by creator"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    campaigns, total = service.list_campaigns(
        session,
        status=status,
        created_by=created_by,
        page=page,
        page_size=page_size,
    )

    return CampaignListResponse(
        items=campaigns,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/{campaign_id}", response_model=CampaignResponse)
def get_campaign(
    campaign_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.view")),
):
    campaign = service.get_campaign(session, campaign_id)
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")

    return campaign

@router.patch("/{campaign_id}", response_model=CampaignResponse)
def update_campaign(
    campaign_id: int,
    data: CampaignUpdateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.create")),
):
    try:
        campaign = service.update_campaign(
            session,
            campaign_id,
            name=data.name,
            subject=data.subject,
            body_html=data.body_html,
            body_text=data.body_text,
            topic_filter=data.topic_filter,
            send_at=data.send_at,
        )
        return campaign
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.delete("/{campaign_id}", status_code=204)
def delete_campaign(
    campaign_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.create")),
):
    try:
        deleted = service.delete_campaign(session, campaign_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Campaign not found")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{campaign_id}/send", response_model=CampaignResponse)
def send_campaign(
    campaign_id: int,
    data: CampaignSendRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.send")),
):
    try:
        campaign = service.schedule_campaign(
            session,
            campaign_id,
            send_at=data.send_at,
        )
        return campaign
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{campaign_id}/stats", response_model=CampaignStatsResponse)
def get_campaign_stats(
    campaign_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.view")),
):
    try:
        stats = service.get_campaign_stats(session, campaign_id)
        return CampaignStatsResponse(**stats)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.get("/{campaign_id}/events")
def list_campaign_events(
    campaign_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("campaigns.view")),
    event_type: str | None = Query(None, description="Filter by event type"),
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
):
    events, total = service.list_campaign_events(
        session,
        campaign_id,
        event_type=event_type,
        page=page,
        page_size=page_size,
    )

    return {
        "items": events,
        "total": total,
        "page": page,
        "page_size": page_size,
    }
