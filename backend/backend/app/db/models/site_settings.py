from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class SiteSetting(Base):
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False, default="")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

def get_bool_setting(session: object, key: str, default: bool = False) -> bool:
    from sqlalchemy.orm import Session

    db: Session = session
    row = db.get(SiteSetting, key)
    if row is None:
        return default
    return row.value.strip().lower() in {"1", "true", "yes", "on"}

def set_setting(session: object, key: str, value: str) -> None:
    from sqlalchemy.orm import Session

    db: Session = session
    row = db.get(SiteSetting, key)
    if row is None:
        row = SiteSetting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    db.commit()
