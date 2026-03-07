from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class WorkflowStatus(str):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    LEGAL_CHECK = "legal_check"
    APPROVED = "approved"
    SCHEDULED = "scheduled"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class WorkflowCreateRequest(BaseModel):
    news_id: int = Field(..., description="News ID")
    author_id: int = Field(..., description="Author admin user ID")

class WorkflowSubmitReviewRequest(BaseModel):
    reviewer_id: int | None = Field(None, description="Assign to specific reviewer")
    comment: str | None = Field(None, max_length=500)

class WorkflowReviewRequest(BaseModel):
    approved: bool = Field(..., description="Approve or reject")
    comment: str | None = Field(None, max_length=500)
    require_legal_check: bool = Field(default=False)

class WorkflowPublishRequest(BaseModel):
    immediate: bool = Field(default=True, description="Publish immediately")
    scheduled_at: datetime | None = Field(None, description="Schedule for later")

class WorkflowScheduleRequest(BaseModel):
    publish_at: datetime = Field(..., description="Scheduled publish time")
    unpublish_at: datetime | None = Field(None, description="Auto-unpublish time")

class WorkflowRollbackRequest(BaseModel):
    revision_id: int = Field(..., description="Revision ID to rollback to")
    reason: str | None = Field(None, max_length=500)


class QualityCheckResponse(BaseModel):
    broken_links: list[str] = []
    missing_alt: list[str] = []
    seo_issues: list[str] = []
    readability_score: float | None = None

class PublishWorkflowResponse(BaseModel):
    id: int
    news_id: int
    workflow_status: str
    author_id: int
    reviewer_id: int | None
    approver_id: int | None
    scheduled_publish_at: datetime | None
    scheduled_unpublish_at: datetime | None
    submitted_for_review_at: datetime | None
    reviewed_at: datetime | None
    approved_at: datetime | None
    published_at: datetime | None
    quality_checks: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}

class ContentRevisionResponse(BaseModel):
    id: int
    news_id: int
    revision_number: int
    is_current: bool
    title: str
    content: str
    excerpt: str | None
    image_url: str | None
    created_by: int
    created_at: datetime
    comment: str | None

    model_config = {"from_attributes": True}

class ContentRevisionCreateRequest(BaseModel):
    comment: str | None = Field(None, max_length=500, description="Revision comment")

class ContentRevisionListResponse(BaseModel):
    items: list[ContentRevisionResponse]
    total: int

class WorkflowListResponse(BaseModel):
    items: list[PublishWorkflowResponse]
    total: int
    page: int
    page_size: int


class MediaAssetResponse(BaseModel):
    id: int
    filename: str
    original_filename: str
    filepath: str
    mime_type: str
    file_size: int
    width: int | None
    height: int | None
    alt_text: str | None
    title: str | None
    has_webp: bool
    webp_filepath: str | None
    uploaded_by: int
    is_public: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class MediaAssetUpdateRequest(BaseModel):
    alt_text: str | None = Field(None, max_length=255)
    title: str | None = Field(None, max_length=255)
    is_public: bool | None = None

class MediaAssetListResponse(BaseModel):
    items: list[MediaAssetResponse]
    total: int
    page: int
    page_size: int
