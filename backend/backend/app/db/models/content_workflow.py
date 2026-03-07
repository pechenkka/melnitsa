from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser
    from app.db.models.news import News

class ContentRevision(Base):
    __tablename__ = "content_revisions"

    id: Mapped[int] = mapped_column(primary_key=True)
    news_id: Mapped[int] = mapped_column(ForeignKey("news.id"), index=True)


    revision_number: Mapped[int] = mapped_column(default=1)
    is_current: Mapped[bool] = mapped_column(default=False, index=True)


    title: Mapped[str] = mapped_column(String(255))
    content: Mapped[str] = mapped_column(Text)
    excerpt: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))


    created_by: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )
    comment: Mapped[str | None] = mapped_column(
        String(500)
    )


    news: Mapped["News"] = relationship()
    creator: Mapped["AdminUser"] = relationship()

    __table_args__ = (
        Index("idx_content_revisions_news_current", "news_id", "is_current"),
    )

    def __repr__(self) -> str:
        return f"<ContentRevision {self.news_id} v{self.revision_number}>"

class PublishWorkflow(Base):
    __tablename__ = "publish_workflows"

    id: Mapped[int] = mapped_column(primary_key=True)
    news_id: Mapped[int] = mapped_column(
        ForeignKey("news.id"), unique=True, index=True
    )


    workflow_status: Mapped[str] = mapped_column(String(30), index=True)

    author_id: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    reviewer_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"))
    approver_id: Mapped[int | None] = mapped_column(ForeignKey("admin_users.id"))


    scheduled_publish_at: Mapped[datetime | None]
    scheduled_unpublish_at: Mapped[datetime | None]


    submitted_for_review_at: Mapped[datetime | None]
    reviewed_at: Mapped[datetime | None]
    approved_at: Mapped[datetime | None]
    published_at: Mapped[datetime | None]


    quality_checks: Mapped[dict | None] = mapped_column(JSONB)


    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, onupdate=datetime.utcnow
    )


    news: Mapped["News"] = relationship()
    author: Mapped["AdminUser"] = relationship(foreign_keys=[author_id])
    reviewer: Mapped["AdminUser | None"] = relationship(foreign_keys=[reviewer_id])
    approver: Mapped["AdminUser | None"] = relationship(foreign_keys=[approver_id])

    __table_args__ = (
        Index(
            "idx_publish_workflow_status_scheduled",
            "workflow_status",
            "scheduled_publish_at",
        ),
    )

    def __repr__(self) -> str:
        return f"<PublishWorkflow news_id={self.news_id} status={self.workflow_status}>"

class MediaAsset(Base):
    __tablename__ = "media_assets"

    id: Mapped[int] = mapped_column(primary_key=True)


    filename: Mapped[str] = mapped_column(String(255))
    original_filename: Mapped[str] = mapped_column(String(255))
    filepath: Mapped[str] = mapped_column(String(500), unique=True)


    mime_type: Mapped[str] = mapped_column(String(100))
    file_size: Mapped[int]
    width: Mapped[int | None]
    height: Mapped[int | None]


    alt_text: Mapped[str | None] = mapped_column(String(255))
    title: Mapped[str | None] = mapped_column(String(255))


    has_webp: Mapped[bool] = mapped_column(default=False)
    webp_filepath: Mapped[str | None] = mapped_column(String(500))


    uploaded_by: Mapped[int] = mapped_column(ForeignKey("admin_users.id"))
    is_public: Mapped[bool] = mapped_column(default=True)

    created_at: Mapped[datetime] = mapped_column(
        default=datetime.utcnow, index=True
    )


    uploader: Mapped["AdminUser"] = relationship()

    def __repr__(self) -> str:
        return f"<MediaAsset {self.filename}>"
