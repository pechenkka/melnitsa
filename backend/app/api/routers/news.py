import logging
from http import HTTPStatus

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_session
from app.db.models.news import Category, News
from app.db.models.site_settings import get_bool_setting
from app.settings import AppSettings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/news", tags=["news"])

@router.get("")
@router.get("/")
async def list_news(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    category: str | None = Query(None),
    session: Session = Depends(get_session),
) -> JSONResponse:
    settings: AppSettings = request.app.state.settings

    if not settings.database_url:
        return JSONResponse(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            content={"ok": False, "error": "database_disabled"},
        )

    try:
        show_demo = get_bool_setting(session, "show_demo_data", default=False)


        if show_demo:
            return JSONResponse(
                status_code=HTTPStatus.OK,
                content={
                    "ok": True,
                    "demo_mode": True,
                    "items": [],
                    "pagination": {
                        "page": page,
                        "per_page": per_page,
                        "total": 0,
                        "pages": 0,
                    },
                },
            )


        conditions = [
            News.is_published.is_(True),
            News.published_at.isnot(None),
            News.is_demo.is_(False),
        ]
        query = select(News).where(and_(*conditions))


        if category:
            query = query.join(Category).where(Category.slug == category)


        query = query.order_by(News.published_at.desc())


        count_query = select(func.count()).select_from(query.subquery())
        total_count = session.scalar(count_query) or 0


        offset = (page - 1) * per_page
        items = session.scalars(query.offset(offset).limit(per_page)).unique().all()


        news_list = [
            {
                "id": item.id,
                "title": item.title,
                "slug": item.slug,
                "summary": item.summary or "",
                "image": item.image,
                "category": item.category.name if item.category else None,
                "tags": [tag.name for tag in item.tags] if item.tags else [],
                "published_at": (
                    item.published_at.isoformat() if item.published_at else None
                ),
            }
            for item in items
        ]

        return JSONResponse(
            status_code=HTTPStatus.OK,
            content={
                "ok": True,
                "demo_mode": False,
                "items": news_list,
                "pagination": {
                    "page": page,
                    "per_page": per_page,
                    "total": total_count,
                    "pages": (total_count + per_page - 1) // per_page,
                },
            },
        )

    except Exception:
        logger.exception("Failed to fetch news")
        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content={"ok": False, "error": "internal_error"},
        )

@router.get("/{slug}")
async def get_news_by_slug(
    request: Request,
    slug: str,
    session: Session = Depends(get_session),
) -> JSONResponse:
    settings: AppSettings = request.app.state.settings

    if not settings.database_url:
        return JSONResponse(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            content={"ok": False, "error": "database_disabled"},
        )

    try:
        show_demo = get_bool_setting(session, "show_demo_data", default=False)

        conditions = [
            News.slug == slug,
            News.is_published.is_(True),
            News.published_at.isnot(None),
        ]
        if not show_demo:
            conditions.append(News.is_demo.is_(False))

        item = session.scalar(select(News).where(and_(*conditions)))

        if not item:
            return JSONResponse(
                status_code=HTTPStatus.NOT_FOUND,
                content={"ok": False, "error": "not_found"},
            )

        return JSONResponse(
            status_code=HTTPStatus.OK,
            content={
                "ok": True,
                "item": {
                    "id": item.id,
                    "title": item.title,
                    "slug": item.slug,
                    "summary": item.summary or "",
                    "body": item.body,
                    "image": item.image,
                    "category": item.category.name if item.category else None,
                    "tags": [tag.name for tag in item.tags] if item.tags else [],
                    "published_at": (
                        item.published_at.isoformat() if item.published_at else None
                    ),
                },
            },
        )

    except Exception:
        logger.exception("Failed to fetch news by slug")
        return JSONResponse(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            content={"ok": False, "error": "internal_error"},
        )
