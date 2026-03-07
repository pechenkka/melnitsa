from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import MediaAsset

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from app.db.models.admin_user import AdminUser as AdminUserType


UPLOAD_DIR = Path("media/uploads")
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_FILE_TYPES = ALLOWED_IMAGE_TYPES | {"application/pdf", "video/mp4"}
MAX_FILE_SIZE = 10 * 1024 * 1024

def ensure_upload_dir():
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

def generate_filename(original_filename: str) -> str:
    ext = Path(original_filename).suffix.lower()
    unique_id = uuid.uuid4().hex[:12]
    timestamp = datetime.utcnow().strftime("%Y%m%d")
    return f"{timestamp}_{unique_id}{ext}"

def calculate_file_hash(file_path: Path) -> str:
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()

def get_image_dimensions(file_path: Path) -> tuple[int, int] | None:
    try:
        with Image.open(file_path) as img:
            return img.size
    except Exception:
        return None

def create_webp_version(file_path: Path, quality: int = 85) -> Path | None:
    try:
        with Image.open(file_path) as img:

            if img.mode in ("RGBA", "LA", "P"):

                background = Image.new("RGB", img.size, (255, 255, 255))
                if img.mode == "P":
                    img = img.convert("RGBA")
                background.paste(img, mask=img.split()[-1] if img.mode in ("RGBA", "LA") else None)
                img = background


            webp_path = file_path.with_suffix(".webp")


            img.save(webp_path, "WEBP", quality=quality, method=6)

            return webp_path
    except Exception as e:
        logger.error(f"WebP conversion failed: {e}")
        return None

def save_uploaded_file(
    file_content: bytes,
    original_filename: str,
    mime_type: str,
    current_user: AdminUserType,
    session: Session,
    alt_text: str | None = None,
    title: str | None = None,
    is_public: bool = True,
) -> MediaAsset:
    if mime_type not in ALLOWED_FILE_TYPES:
        raise ValueError(f"File type {mime_type} not allowed")


    file_size = len(file_content)
    if file_size > MAX_FILE_SIZE:
        raise ValueError(f"File size {file_size} exceeds limit {MAX_FILE_SIZE}")


    ensure_upload_dir()


    filename = generate_filename(original_filename)
    file_path = UPLOAD_DIR / filename


    with open(file_path, "wb") as f:
        f.write(file_content)


    width, height = None, None
    if mime_type in ALLOWED_IMAGE_TYPES:
        dimensions = get_image_dimensions(file_path)
        if dimensions:
            width, height = dimensions


    webp_filepath = None
    has_webp = False
    if mime_type in {"image/jpeg", "image/png"}:
        webp_path = create_webp_version(file_path)
        if webp_path:
            has_webp = True
            webp_filepath = str(webp_path.relative_to(UPLOAD_DIR.parent))


    media_asset = MediaAsset(
        filename=filename,
        original_filename=original_filename,
        filepath=str(file_path.relative_to(UPLOAD_DIR.parent)),
        mime_type=mime_type,
        file_size=file_size,
        width=width,
        height=height,
        alt_text=alt_text,
        title=title,
        has_webp=has_webp,
        webp_filepath=webp_filepath,
        uploaded_by=current_user.id,
        is_public=is_public,
        created_at=datetime.utcnow(),
    )

    session.add(media_asset)
    session.commit()
    session.refresh(media_asset)

    return media_asset

def list_media_assets(
    session: Session,
    mime_type: str | None = None,
    uploaded_by: int | None = None,
    is_public: bool | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[MediaAsset], int]:
    stmt = select(MediaAsset)

    if mime_type:
        stmt = stmt.where(MediaAsset.mime_type == mime_type)
    if uploaded_by is not None:
        stmt = stmt.where(MediaAsset.uploaded_by == uploaded_by)
    if is_public is not None:
        stmt = stmt.where(MediaAsset.is_public == is_public)


    count_stmt = select(MediaAsset.id).select_from(stmt.subquery())
    total = len(session.execute(count_stmt).all())


    stmt = stmt.order_by(MediaAsset.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    assets = list(session.scalars(stmt).all())

    return assets, total

def get_media_asset(session: Session, asset_id: int) -> MediaAsset | None:
    return session.get(MediaAsset, asset_id)

def update_media_asset(
    session: Session,
    asset_id: int,
    alt_text: str | None = None,
    title: str | None = None,
    is_public: bool | None = None,
) -> MediaAsset:
    asset = session.get(MediaAsset, asset_id)
    if not asset:
        raise ValueError(f"Media asset {asset_id} not found")

    if alt_text is not None:
        asset.alt_text = alt_text
    if title is not None:
        asset.title = title
    if is_public is not None:
        asset.is_public = is_public

    session.commit()
    session.refresh(asset)

    return asset

def delete_media_asset(session: Session, asset_id: int) -> bool:
    asset = session.get(MediaAsset, asset_id)
    if not asset:
        return False


    try:
        file_path = Path(asset.filepath)
        if file_path.exists():
            file_path.unlink()

        if asset.has_webp and asset.webp_filepath:
            webp_path = Path(asset.webp_filepath)
            if webp_path.exists():
                webp_path.unlink()
    except Exception as e:
        logger.error(f"Error deleting files: {e}")


    session.delete(asset)
    session.commit()

    return True

def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

def search_media_assets(
    session: Session,
    query: str,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[MediaAsset], int]:
    safe_query = _escape_like(query)
    stmt = select(MediaAsset).where(
        (MediaAsset.original_filename.ilike(f"%{safe_query}%", escape="\\"))
        | (MediaAsset.alt_text.ilike(f"%{safe_query}%", escape="\\"))
        | (MediaAsset.title.ilike(f"%{safe_query}%", escape="\\"))
    )


    count_stmt = select(MediaAsset.id).select_from(stmt.subquery())
    total = len(session.execute(count_stmt).all())


    stmt = stmt.order_by(MediaAsset.created_at.desc())
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)

    assets = list(session.scalars(stmt).all())

    return assets, total
