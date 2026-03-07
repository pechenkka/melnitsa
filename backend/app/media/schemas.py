from datetime import datetime

from pydantic import BaseModel, Field

class MediaAssetResponse(BaseModel):
    id: int
    filename: str
    original_filename: str
    filepath: str
    mime_type: str
    file_size: int
    width: int | None = None
    height: int | None = None
    alt_text: str | None = None
    title: str | None = None
    has_webp: bool
    webp_filepath: str | None = None
    uploaded_by: int
    is_public: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class MediaAssetUpdateRequest(BaseModel):
    alt_text: str | None = Field(None, max_length=500)
    title: str | None = Field(None, max_length=200)
    is_public: bool | None = None

class MediaAssetListResponse(BaseModel):
    items: list[MediaAssetResponse]
    total: int
    page: int
    page_size: int
