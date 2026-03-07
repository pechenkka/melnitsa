from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import (
    AdminUser,
    ContentRevision,
    News,
    PublishWorkflow,
)
from app.workflows.schemas import (
    WorkflowPublishRequest,
    WorkflowReviewRequest,
    WorkflowScheduleRequest,
    WorkflowSubmitReviewRequest,
)

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType

def get_or_create_workflow(
    session: Session, news_id: int, author: AdminUserType
) -> PublishWorkflow:
    workflow = session.scalar(
        select(PublishWorkflow).where(PublishWorkflow.news_id == news_id)
    )

    if not workflow:
        workflow = PublishWorkflow(
            news_id=news_id,
            workflow_status="draft",
            author_id=author.id,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        session.add(workflow)
        session.commit()
        session.refresh(workflow)

    return workflow

def create_revision(
    session: Session,
    news_id: int,
    current_user: AdminUserType,
    comment: str | None = None,
) -> ContentRevision:
    news = session.get(News, news_id)
    if not news:
        raise ValueError(f"News {news_id} not found")


    last_revision = session.scalar(
        select(ContentRevision)
        .where(ContentRevision.news_id == news_id)
        .order_by(ContentRevision.revision_number.desc())
    )

    revision_number = (last_revision.revision_number + 1) if last_revision else 1


    session.query(ContentRevision).filter(
        ContentRevision.news_id == news_id
    ).update({"is_current": False})


    revision = ContentRevision(
        news_id=news_id,
        revision_number=revision_number,
        is_current=True,
        title=news.title,
        content=news.body,
        excerpt=news.summary if hasattr(news, "summary") else None,
        image_url=news.image if hasattr(news, "image") else None,
        created_by=current_user.id,
        created_at=datetime.utcnow(),
        comment=comment,
    )

    session.add(revision)
    session.commit()
    session.refresh(revision)

    return revision

def list_workflows(
    session: Session,
    status: str | None = None,
    author_id: int | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[PublishWorkflow], int]:
    stmt = select(PublishWorkflow)

    if status:
        stmt = stmt.where(PublishWorkflow.workflow_status == status)
    if author_id is not None:
        stmt = stmt.where(PublishWorkflow.author_id == author_id)


    count_stmt = select(PublishWorkflow.id).select_from(stmt.subquery())
    total = len(session.execute(count_stmt).all())


    stmt = stmt.order_by(PublishWorkflow.updated_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    workflows = list(session.scalars(stmt).all())

    return workflows, total

def get_workflow(session: Session, news_id: int) -> PublishWorkflow | None:
    return session.scalar(
        select(PublishWorkflow).where(PublishWorkflow.news_id == news_id)
    )

def submit_for_review(
    session: Session,
    news_id: int,
    data: WorkflowSubmitReviewRequest,
    current_user: AdminUserType,
) -> PublishWorkflow:
    workflow = get_or_create_workflow(session, news_id, current_user)

    if workflow.workflow_status not in ("draft", "in_review"):
        raise ValueError(
            f"Cannot submit from status {workflow.workflow_status}"
        )

    workflow.workflow_status = "in_review"
    workflow.reviewer_id = data.reviewer_id
    workflow.submitted_for_review_at = datetime.utcnow()
    workflow.updated_at = datetime.utcnow()


    create_revision(session, news_id, current_user, comment=data.comment)

    session.commit()
    session.refresh(workflow)

    return workflow

def review_workflow(
    session: Session,
    news_id: int,
    data: WorkflowReviewRequest,
    current_user: AdminUserType,
) -> PublishWorkflow:
    workflow = get_workflow(session, news_id)
    if not workflow:
        raise ValueError(f"Workflow for news {news_id} not found")

    if workflow.workflow_status != "in_review":
        raise ValueError(
            f"Cannot review from status {workflow.workflow_status}"
        )

    if data.approved:
        if data.require_legal_check:
            workflow.workflow_status = "legal_check"
        else:
            workflow.workflow_status = "approved"
            workflow.approved_at = datetime.utcnow()
            workflow.approver_id = current_user.id
    else:

        workflow.workflow_status = "draft"

    workflow.reviewed_at = datetime.utcnow()
    workflow.reviewer_id = current_user.id
    workflow.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(workflow)

    return workflow

def approve_workflow(
    session: Session, news_id: int, current_user: AdminUserType
) -> PublishWorkflow:
    workflow = get_workflow(session, news_id)
    if not workflow:
        raise ValueError(f"Workflow for news {news_id} not found")

    if workflow.workflow_status != "legal_check":
        raise ValueError(
            f"Cannot approve from status {workflow.workflow_status}"
        )

    workflow.workflow_status = "approved"
    workflow.approved_at = datetime.utcnow()
    workflow.approver_id = current_user.id
    workflow.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(workflow)

    return workflow

def publish_workflow(
    session: Session,
    news_id: int,
    data: WorkflowPublishRequest,
    current_user: AdminUserType,
) -> PublishWorkflow:
    workflow = get_workflow(session, news_id)
    if not workflow:
        raise ValueError(f"Workflow for news {news_id} not found")

    if workflow.workflow_status not in ("approved", "scheduled"):
        raise ValueError(
            f"Cannot publish from status {workflow.workflow_status}"
        )

    if data.immediate:
        workflow.workflow_status = "published"
        workflow.published_at = datetime.utcnow()


        news = session.get(News, news_id)
        if news and hasattr(news, "published_at"):
            news.published_at = datetime.utcnow()
    else:
        workflow.workflow_status = "scheduled"
        workflow.scheduled_publish_at = data.scheduled_at

    workflow.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(workflow)

    return workflow

def schedule_workflow(
    session: Session,
    news_id: int,
    data: WorkflowScheduleRequest,
    current_user: AdminUserType,
) -> PublishWorkflow:
    workflow = get_workflow(session, news_id)
    if not workflow:
        raise ValueError(f"Workflow for news {news_id} not found")

    if workflow.workflow_status != "approved":
        raise ValueError(
            f"Cannot schedule from status {workflow.workflow_status}"
        )

    workflow.workflow_status = "scheduled"
    workflow.scheduled_publish_at = data.publish_at
    workflow.scheduled_unpublish_at = data.unpublish_at
    workflow.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(workflow)

    return workflow

def rollback_to_revision(
    session: Session, news_id: int, revision_id: int, current_user: AdminUserType
) -> tuple[PublishWorkflow, ContentRevision]:
    workflow = get_workflow(session, news_id)
    if not workflow:
        raise ValueError(f"Workflow for news {news_id} not found")


    revision = session.get(ContentRevision, revision_id)
    if not revision or revision.news_id != news_id:
        raise ValueError(f"Revision {revision_id} not found for news {news_id}")


    news = session.get(News, news_id)
    if not news:
        raise ValueError(f"News {news_id} not found")


    news.title = revision.title
    news.body = revision.content
    if hasattr(news, "summary"):
        news.summary = revision.excerpt
    if hasattr(news, "image"):
        news.image = revision.image_url


    new_revision = create_revision(
        session,
        news_id,
        current_user,
        comment=f"Rolled back to revision {revision.revision_number}",
    )


    workflow.workflow_status = "draft"
    workflow.updated_at = datetime.utcnow()

    session.commit()
    session.refresh(workflow)

    return workflow, new_revision

def list_revisions(
    session: Session, news_id: int
) -> list[ContentRevision]:
    stmt = (
        select(ContentRevision)
        .where(ContentRevision.news_id == news_id)
        .order_by(ContentRevision.revision_number.desc())
    )
    return list(session.scalars(stmt).all())

def get_revision(
    session: Session, revision_id: int
) -> ContentRevision | None:
    return session.get(ContentRevision, revision_id)

def run_quality_checks(session: Session, news_id: int) -> dict:
    news = session.get(News, news_id)
    if not news:
        return {}

    quality_checks = {
        "broken_links": [],
        "missing_alt": [],
        "seo_issues": [],
    }


    if not news.title or len(news.title) < 10:
        quality_checks["seo_issues"].append("Title too short (< 10 characters)")


    if not news.body or len(news.body) < 100:
        quality_checks["seo_issues"].append("Content too short (< 100 characters)")


    if hasattr(news, "summary") and not news.summary:
        quality_checks["seo_issues"].append("Missing excerpt")


    if hasattr(news, "image") and not news.image:
        quality_checks["seo_issues"].append("Missing featured image")

    return quality_checks
