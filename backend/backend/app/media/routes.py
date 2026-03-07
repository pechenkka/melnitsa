from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.admin.context import get_current_admin_user
from app.db.models import AdminUser
from app.db.session import get_db
from app.media import service
from app.media.schemas import (
    MediaAssetListResponse,
    MediaAssetResponse,
    MediaAssetUpdateRequest,
)

router = APIRouter(prefix="/api/admin/media", tags=["media"])


SessionDep = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[AdminUser, Depends(get_current_admin_user)]

@router.post("/upload", response_model=MediaAssetResponse, status_code=201)
async def upload_media(
    file: UploadFile = File(...),
    alt_text: str | None = Form(None),
    title: str | None = Form(None),
    is_public: bool = Form(True),
    session: SessionDep = None,
    current_user: AdminUser = Depends(require_permission("media.upload")),
):
    file_content = await file.read()


    mime_type = file.content_type
    if not mime_type:
        raise HTTPException(status_code=400, detail="Cannot determine file type")

    try:
        media_asset = service.save_uploaded_file(
            file_content=file_content,
            original_filename=file.filename,
            mime_type=mime_type,
            current_user=current_user,
            session=session,
            alt_text=alt_text,
            title=title,
            is_public=is_public,
        )
        return media_asset
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/", response_model=MediaAssetListResponse)
def list_media(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("media.manage")),
    mime_type: str | None = Query(None, description="Filter by MIME type"),
    uploaded_by: int | None = Query(None, description="Filter by uploader"),
    is_public: bool | None = Query(None, description="Filter by public/private"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    assets, total = service.list_media_assets(
        session,
        mime_type=mime_type,
        uploaded_by=uploaded_by,
        is_public=is_public,
        page=page,
        page_size=page_size,
    )

    return MediaAssetListResponse(
        items=assets,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/search", response_model=MediaAssetListResponse)
def search_media(
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("media.manage")),
    q: str = Query(..., min_length=1, description="Search query"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
):
    assets, total = service.search_media_assets(
        session,
        query=q,
        page=page,
        page_size=page_size,
    )

    return MediaAssetListResponse(
        items=assets,
        total=total,
        page=page,
        page_size=page_size,
    )

@router.get("/{asset_id}", response_model=MediaAssetResponse)
def get_media(
    asset_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("media.manage")),
):
    asset = service.get_media_asset(session, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Media asset not found")

    return asset

@router.patch("/{asset_id}", response_model=MediaAssetResponse)
def update_media(
    asset_id: int,
    data: MediaAssetUpdateRequest,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("media.manage")),
):
    try:
        asset = service.update_media_asset(
            session,
            asset_id,
            alt_text=data.alt_text,
            title=data.title,
            is_public=data.is_public,
        )
        return asset
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

@router.delete("/{asset_id}", status_code=204)
def delete_media(
    asset_id: int,
    session: SessionDep,
    current_user: AdminUser = Depends(require_permission("media.delete")),
):
    deleted = service.delete_media_asset(session, asset_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Media asset not found")

@router.get("/{asset_id}/file")
def serve_media_file(
    asset_id: int,
    session: SessionDep,
    webp: bool = Query(False, description="Serve WebP version if available"),
):
    asset = service.get_media_asset(session, asset_id)
    if not asset:
        raise HTTPException(status_code=404, detail="Media asset not found")


    if not asset.is_public:
        raise HTTPException(status_code=403, detail="This file is not public")


    if webp and asset.has_webp and asset.webp_filepath:
        return FileResponse(
            asset.webp_filepath,
            media_type="image/webp",
            filename=asset.filename.replace(asset.filename.split(".")[-1], "webp"),
        )


    return FileResponse(
        asset.filepath,
        media_type=asset.mime_type,
        filename=asset.original_filename,
    )
