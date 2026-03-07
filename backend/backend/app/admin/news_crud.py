from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, UploadFile, status
from pydantic import AliasChoices, BaseModel, Field, model_validator
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.exc import ObjectDeletedError

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.news import Category, News, Tag
from app.db.models.admin_role import AdminPermission

import re

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

def _slugify(text: str) -> str:
    slug = text.lower().strip()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "untitled"

router = APIRouter(tags=["admin_news"], prefix="/admin/api/news")

_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024

def _get_img_news_dir(request: Request) -> Path:
    settings = request.app.state.settings
    if getattr(settings, "frontend_static_dir", None):
        static_dir = Path(settings.frontend_static_dir).expanduser().resolve()
    else:


        static_dir = Path(__file__).resolve().parents[3]
    return static_dir / "img" / "news"

@router.post("/upload")
async def upload_news_image(
    request: Request,
    file: UploadFile = File(...),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_UPDATE)),
) -> dict:
    if not (file.content_type or "").startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only image files are allowed",
        )

    ext = Path(file.filename or "").suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported extension. Allowed: {', '.join(sorted(_ALLOWED_EXTENSIONS))}",
        )

    content = await file.read()
    if len(content) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="File too large. Maximum size is 10 MB",
        )

    img_news_dir = _get_img_news_dir(request)
    img_news_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    (img_news_dir / filename).write_bytes(content)

    logger.info("News image uploaded: %s by admin_id=%s", filename, admin_user.id)
    return {"ok": True, "image_url": f"/img/news/{filename}"}


class NewsCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    slug: str = Field(..., min_length=1, max_length=255)
    summary: str | None = Field(None, max_length=500)
    body: str | None = Field(
        default=None, validation_alias=AliasChoices("body", "content")
    )
    image: str = Field(..., min_length=1, max_length=500)
    category_id: int | None = None
    is_published: bool = Field(default=False)
    is_demo: bool = Field(default=False)
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_body(self) -> "NewsCreate":
        body = (self.body or "").strip()
        if not body:
            raise ValueError("body is required")
        self.body = body
        return self

class NewsUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    slug: str | None = Field(None, min_length=1, max_length=255)
    summary: str | None = Field(None, max_length=500)
    body: str | None = Field(
        default=None, validation_alias=AliasChoices("body", "content")
    )
    image: str | None = Field(None, max_length=500)
    category_id: int | None = None
    is_published: bool | None = None
    is_demo: bool | None = None
    tags: list[str] | None = None

class NewsResponse(BaseModel):
    id: int
    title: str
    slug: str
    summary: str | None
    body: str | None
    category: str | None
    tags: list[str]
    is_published: bool
    published_at: datetime | None
    created_at: datetime
    updated_at: datetime

@router.get("")
async def list_news(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_READ)),
) -> dict:
    try:
        total = db.query(News).count()
        offset = (page - 1) * per_page

        news_items = (
            db.query(News)
            .options(selectinload(News.category), selectinload(News.tags))
            .order_by(News.created_at.desc())
            .offset(offset)
            .limit(per_page)
            .all()
        )

        items = [
            {
                "id": item.id,
                "title": item.title,
                "slug": item.slug,
                "summary": item.summary,
                "image": item.image,
                "is_published": item.is_published,
                "is_demo": item.is_demo,
                "published_at": (
                    item.published_at.isoformat() if item.published_at else None
                ),
                "category": item.category.name if item.category else None,
                "tags": [tag.name for tag in item.tags],
                "created_at": item.created_at.isoformat(),
                "updated_at": item.updated_at.isoformat(),
            }
            for item in news_items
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
        logger.exception("Failed to list news")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list news",
        )

@router.post("")
async def create_news(
    request: Request,
    body: NewsCreate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_CREATE)),
) -> dict:
    try:

        existing = db.query(News).filter_by(slug=body.slug).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_CONFLICT,
                detail="Slug already exists",
            )


        news = News(
            title=body.title,
            slug=body.slug,
            summary=body.summary,
            body=body.body,
            image=body.image,
            is_published=body.is_published,
            is_demo=body.is_demo,
        )


        if body.category_id:
            category = db.query(Category).filter_by(id=body.category_id).first()
            if not category:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Category not found",
                )
            news.category_id = body.category_id


        if body.is_published:
            news.published_at = datetime.now(timezone.utc)

        db.add(news)
        db.flush()


        if body.tags:
            for tag_name in body.tags:
                tag = db.query(Tag).filter_by(name=tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name, slug=_slugify(tag_name))
                    db.add(tag)
                news.tags.append(tag)

        db.commit()
        db.refresh(news)

        logger.info("News created: %s by admin_id=%s", news.id, admin_user.id)

        return {
            "ok": True,
            "id": news.id,
            "message": "News created successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create news")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create news",
        )

@router.get("/{news_id}")
async def get_news(
    request: Request,
    news_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_READ)),
) -> dict:
    try:

        news = (
            db.query(News)
            .options(selectinload(News.category), selectinload(News.tags))
            .filter_by(id=news_id)
            .first()
        )
        if not news:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="News not found",
            )


        if sa_inspect(news).deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="News not found",
            )

        return {
            "ok": True,
            "item": {
                "id": news.id,
                "title": news.title,
                "slug": news.slug,
                "summary": news.summary,
                "body": news.body,
                "image": news.image,
                "category": news.category.name if news.category else None,
                "category_id": news.category_id,
                "tags": [tag.name for tag in news.tags],
                "is_published": news.is_published,
                "is_demo": news.is_demo,
                "published_at": (
                    news.published_at.isoformat() if news.published_at else None
                ),
                "created_at": news.created_at.isoformat(),
                "updated_at": news.updated_at.isoformat(),
            },
        }

    except HTTPException:
        raise
    except ObjectDeletedError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="News not found",
        )
    except Exception:
        logger.exception("Failed to get news")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get news",
        )

@router.put("/{news_id}")
async def update_news(
    request: Request,
    news_id: int,
    body: NewsUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_UPDATE)),
) -> dict:
    try:
        news = db.query(News).filter_by(id=news_id).first()
        if not news:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="News not found",
            )


        if body.slug and body.slug != news.slug:
            existing = db.query(News).filter_by(slug=body.slug).first()
            if existing:
                raise HTTPException(
                    status_code=status.HTTP_CONFLICT,
                    detail="Slug already exists",
                )
            news.slug = body.slug


        if body.title is not None:
            news.title = body.title
        if body.summary is not None:
            news.summary = body.summary
        if body.body is not None:
            news.body = body.body
        if body.image is not None:
            news.image = body.image
        if body.category_id is not None:
            if body.category_id > 0:
                category = db.query(Category).filter_by(id=body.category_id).first()
                if not category:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail="Category not found",
                    )
                news.category_id = body.category_id
            else:
                news.category_id = None


        if body.is_demo is not None:
            news.is_demo = body.is_demo


        if body.is_published is not None:
            if body.is_published and not news.is_published:
                news.published_at = datetime.now(timezone.utc)
            elif not body.is_published and news.is_published:
                news.published_at = None
            news.is_published = body.is_published


        if body.tags is not None:
            news.tags.clear()
            for tag_name in body.tags:
                tag = db.query(Tag).filter_by(name=tag_name).first()
                if not tag:
                    tag = Tag(name=tag_name, slug=_slugify(tag_name))
                    db.add(tag)
                news.tags.append(tag)

        db.commit()
        logger.info("News updated: %s by admin_id=%s", news_id, admin_user.id)

        return {
            "ok": True,
            "message": "News updated successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update news")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update news",
        )

@router.delete("/{news_id}")
async def delete_news(
    request: Request,
    news_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.NEWS_DELETE)),
) -> dict:
    try:
        news = db.query(News).filter_by(id=news_id).first()
        if not news:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="News not found",
            )

        db.delete(news)
        db.commit()

        logger.info("News deleted: %s by admin_id=%s", news_id, admin_user.id)

        return {
            "ok": True,
            "message": "News deleted successfully",
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete news")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete news",
        )
