from datetime import datetime

from pydantic import BaseModel, Field

class NotificationResponse(BaseModel):
    id: int
    recipient_id: int
    notification_type: str
    title: str
    message: str
    severity: str
    is_read: bool
    related_entity_type: str | None = None
    related_entity_id: int | None = None
    action_url: str | None = None
    created_at: datetime
    read_at: datetime | None = None

    model_config = {"from_attributes": True}

class NotificationListResponse(BaseModel):
    items: list[NotificationResponse]
    total: int
    unread_count: int
    page: int
    page_size: int

class NotificationMarkReadRequest(BaseModel):
    notification_ids: list[int] = Field(..., min_length=1)

class NotificationCreateRequest(BaseModel):
    recipient_id: int
    notification_type: str = Field(..., max_length=50)
    title: str = Field(..., max_length=200)
    message: str = Field(..., max_length=1000)
    severity: str = Field(default="info", pattern="^(info|warning|critical)$")
    related_entity_type: str | None = Field(None, max_length=50)
    related_entity_id: int | None = None
    action_url: str | None = Field(None, max_length=500)
