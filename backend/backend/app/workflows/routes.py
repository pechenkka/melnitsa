from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.admin.context import get_current_admin_user
from app.db.models import AdminUser
from app.db.session import get_db
from app.workflows import service
from app.workflows.schemas import (
    ContentRevisionCreateRequest,
    ContentRevisionListResponse,
    ContentRevisionResponse,
    PublishWorkflowResponse,
    QualityCheckResponse,
    WorkflowListResponse,
    WorkflowPublishRequest,
    WorkflowReviewRequest,
    WorkflowRollbackRequest,
    WorkflowScheduleRequest,
    WorkflowSubmitReviewRequest,
)

router = APIRouter(prefix="/api/admin/workflows", tags=["workflows"])
revisions_router = APIRouter(prefix="/api/admin/news", tags=["revisions"])


SessionDep = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[AdminUser, Depends(get_current_admin_user)]

@router.get("/", response_model=WorkflowListResponse)
def list_workflows(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.review")),
    status: str | None = Query(None, description="Filter by workflow status"),
    author_id: int | None = Query(None, description="Filter by author"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    workflows, total = service.list_workflows(
        session,
        status=status,
        author_id=author_id,
        page=page,
        page_size=page_size,
    )

    return WorkflowListResponse(
        items=workflows,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/{news_id}", response_model=PublishWorkflowResponse)
def get_workflow(
    news_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.draft")),
):
    workflow = service.get_workflow(session, news_id)
    if not workflow:

        workflow = service.get_or_create_workflow(session, news_id, current_user)

    return workflow

@router.post("/{news_id}/submit", response_model=PublishWorkflowResponse)
def submit_for_review(
    news_id: int,
    data: WorkflowSubmitReviewRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.submit_review")),
):
    try:
        workflow = service.submit_for_review(session, news_id, data, current_user)
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{news_id}/review", response_model=PublishWorkflowResponse)
def review_workflow(
    news_id: int,
    data: WorkflowReviewRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.review")),
):
    try:
        workflow = service.review_workflow(session, news_id, data, current_user)
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{news_id}/approve", response_model=PublishWorkflowResponse)
def approve_workflow(
    news_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.approve")),
):
    try:
        workflow = service.approve_workflow(session, news_id, current_user)
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{news_id}/publish", response_model=PublishWorkflowResponse)
def publish_workflow(
    news_id: int,
    data: WorkflowPublishRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.publish")),
):
    try:
        workflow = service.publish_workflow(session, news_id, data, current_user)
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{news_id}/schedule", response_model=PublishWorkflowResponse)
def schedule_workflow(
    news_id: int,
    data: WorkflowScheduleRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.publish")),
):
    try:
        workflow = service.schedule_workflow(session, news_id, data, current_user)
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{news_id}/rollback", response_model=PublishWorkflowResponse)
def rollback_workflow(
    news_id: int,
    data: WorkflowRollbackRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.rollback")),
):
    try:
        workflow, revision = service.rollback_to_revision(
            session, news_id, data.revision_id, current_user
        )
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{news_id}/quality-checks", response_model=QualityCheckResponse)
def get_quality_checks(
    news_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.draft")),
):
    checks = service.run_quality_checks(session, news_id)
    return QualityCheckResponse(**checks)

@revisions_router.get("/{news_id}/revisions", response_model=ContentRevisionListResponse)
def list_revisions(
    news_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.draft")),
):
    revisions = service.list_revisions(session, news_id)

    return ContentRevisionListResponse(
        items=revisions,
        total=len(revisions),
    )

@revisions_router.post("/{news_id}/revisions", response_model=ContentRevisionResponse, status_code=201)
def create_revision(
    news_id: int,
    data: ContentRevisionCreateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.draft")),
):
    try:
        revision = service.create_revision(
            session, news_id, current_user, comment=data.comment
        )
        return revision
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@revisions_router.get("/{news_id}/revisions/{revision_id}", response_model=ContentRevisionResponse)
def get_revision(
    news_id: int,
    revision_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.draft")),
):
    revision = service.get_revision(session, revision_id)
    if not revision or revision.news_id != news_id:
        raise HTTPException(status_code=404, detail="Revision not found")

    return revision

@revisions_router.post("/{news_id}/restore/{revision_id}", response_model=PublishWorkflowResponse)
def restore_revision(
    news_id: int,
    revision_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("content.rollback")),
):
    try:
        workflow, _ = service.rollback_to_revision(
            session, news_id, revision_id, current_user
        )
        return workflow
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
