from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

class ChatbotQA(Base):
    __tablename__ = "chatbot_qa"
    __table_args__ = (
        Index("ix_chatbot_qa_category", "category"),
        Index("ix_chatbot_qa_sort_order", "sort_order"),
        Index("ix_chatbot_qa_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    keywords: Mapped[list] = mapped_column(JSON, nullable=False, default=list)

    answer_ru: Mapped[str] = mapped_column(Text, nullable=False)

    translations: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    category: Mapped[str | None] = mapped_column(String(100))
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="1")
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    suggestions: Mapped[list["ChatbotSuggestion"]] = relationship(
        "ChatbotSuggestion",
        back_populates="qa",
        foreign_keys="ChatbotSuggestion.qa_id",
        passive_deletes=True,
    )

class ChatbotSuggestion(Base):
    __tablename__ = "chatbot_suggestions"
    __table_args__ = (
        Index("ix_chatbot_suggestions_sort_order", "sort_order"),
        Index("ix_chatbot_suggestions_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    text_ru: Mapped[str] = mapped_column(String(500), nullable=False)

    translations: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)

    qa_id: Mapped[int | None] = mapped_column(
        ForeignKey("chatbot_qa.id", ondelete="SET NULL")
    )
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0")
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="1")
    is_demo: Mapped[bool] = mapped_column(Boolean, server_default="0")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    qa: Mapped["ChatbotQA | None"] = relationship(
        "ChatbotQA",
        back_populates="suggestions",
        foreign_keys=[qa_id],
    )
