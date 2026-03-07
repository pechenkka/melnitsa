from datetime import datetime

from pydantic import BaseModel, Field

class CampaignCreateRequest(BaseModel):
    name: str = Field(..., max_length=200)
    subject: str = Field(..., max_length=300)
    body_html: str
    body_text: str | None = None
    topic_filter: str | None = Field(None, max_length=100)
    send_at: datetime | None = None

class CampaignUpdateRequest(BaseModel):
    name: str | None = Field(None, max_length=200)
    subject: str | None = Field(None, max_length=300)
    body_html: str | None = None
    body_text: str | None = None
    topic_filter: str | None = Field(None, max_length=100)
    send_at: datetime | None = None

class CampaignResponse(BaseModel):
    id: int
    name: str
    subject: str
    html_content: str
    text_content: str | None = None
    target_topics: list[str] | None = None
    status: str
    scheduled_at: datetime | None = None
    sent_at: datetime | None = None
    total_recipients: int
    sent_count: int
    opened_count: int
    clicked_count: int
    failed_count: int
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}

class CampaignListResponse(BaseModel):
    items: list[CampaignResponse]
    total: int
    page: int
    page_size: int

class CampaignSendRequest(BaseModel):
    send_at: datetime | None = None

class CampaignEventResponse(BaseModel):
    id: int
    campaign_id: int
    subscriber_id: int
    event_type: str
    link_url: str | None = None
    ip_address: str | None = None
    user_agent: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}

class CampaignStatsResponse(BaseModel):
    campaign_id: int
    total_recipients: int
    sent_count: int
    opened_count: int
    clicked_count: int
    failed_count: int
    open_rate: float
    click_rate: float
