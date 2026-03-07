from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class TicketType(str):
    SUPPORT = "support"
    QUOTE = "quote"
    COMPLAINT = "complaint"
    HANDOFF = "handoff"

class TicketPriority(str):
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"

class TicketStatus(str):
    NEW = "new"
    ASSIGNED = "assigned"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    RESOLVED = "resolved"
    CLOSED = "closed"


class TicketCreateRequest(BaseModel):
    lead_id: int | None = None
    subscriber_id: int | None = None
    type: str = Field(..., description="Ticket type")
    priority: str = Field(default="normal", description="Ticket priority")
    subject: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    intent_tags: list[str] | None = None

class TicketUpdateRequest(BaseModel):
    priority: str | None = None
    status: str | None = None
    subject: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    intent_tags: list[str] | None = None

class TicketAssignRequest(BaseModel):
    operator_id: int = Field(..., description="Admin user ID to assign to")

class TicketStatusChangeRequest(BaseModel):
    new_status: str = Field(..., description="New status")
    reason: str | None = Field(None, max_length=500, description="Reason for change")

class TicketMessageCreateRequest(BaseModel):
    message: str = Field(..., min_length=1, description="Message text")
    is_internal: bool = Field(default=False, description="Internal note (operators only)")

class MacroApplyRequest(BaseModel):
    macro_id: int = Field(..., description="Macro ID to apply")


class TicketMessageResponse(BaseModel):
    id: int
    ticket_id: int
    author_type: str
    author_id: int | None
    author_name: str | None
    message: str
    is_internal: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class TicketStatusHistoryResponse(BaseModel):
    id: int
    from_status: str | None
    to_status: str
    changed_by: int
    changed_at: datetime
    reason: str | None

    model_config = {"from_attributes": True}

class TicketResponse(BaseModel):
    id: int
    ticket_number: str
    lead_id: int | None
    subscriber_id: int | None
    type: str
    priority: str
    status: str
    subject: str
    description: str | None
    intent_tags: list[str] | None
    assigned_to: int | None
    assigned_at: datetime | None
    sla_policy_id: int | None
    first_response_due: datetime | None
    first_response_at: datetime | None
    resolution_due: datetime | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    closed_at: datetime | None

    model_config = {"from_attributes": True}

class TicketDetailResponse(TicketResponse):
    messages: list[TicketMessageResponse] = []
    status_history: list[TicketStatusHistoryResponse] = []

class TicketListResponse(BaseModel):
    items: list[TicketResponse]
    total: int
    page: int
    page_size: int


class SLAPolicyResponse(BaseModel):
    id: int
    name: str
    description: str | None
    applies_to_types: list[str] | None
    applies_to_priorities: list[str] | None
    first_response_minutes: int
    resolution_minutes: int
    business_hours_only: bool
    business_hours: dict | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class SLAPolicyCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: str | None = None
    applies_to_types: list[str] = Field(default_factory=list)
    applies_to_priorities: list[str] = Field(default_factory=list)
    first_response_minutes: int = Field(default=60, gt=0)
    resolution_minutes: int = Field(default=1440, gt=0)
    business_hours_only: bool = False
    business_hours: dict | None = None

class SLAPolicyUpdateRequest(BaseModel):
    description: str | None = None
    applies_to_types: list[str] | None = None
    applies_to_priorities: list[str] | None = None
    first_response_minutes: int | None = Field(None, gt=0)
    resolution_minutes: int | None = Field(None, gt=0)
    business_hours_only: bool | None = None
    business_hours: dict | None = None
    is_active: bool | None = None


class OperatorMacroResponse(BaseModel):
    id: int
    name: str
    category: str
    actions: dict
    created_by: int
    is_shared: bool
    created_at: datetime

    model_config = {"from_attributes": True}

class OperatorMacroCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    category: str = Field(..., min_length=1, max_length=50)
    actions: dict = Field(..., description="Macro actions JSON")
    is_shared: bool = Field(default=True)
