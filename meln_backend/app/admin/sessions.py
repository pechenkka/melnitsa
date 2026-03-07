from __future__ import annotations

import hmac
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import logging

from sqlalchemy import DateTime, ForeignKey, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column, Session

from app.db.base import Base

logger = logging.getLogger(__name__)

_SESSION_HMAC_SECRET: bytes | None = None
_raw = os.environ.get("SESSION_HMAC_SECRET", "")
if _raw:
    _SESSION_HMAC_SECRET = _raw.encode("utf-8")
else:
    logger.warning(
        "SESSION_HMAC_SECRET is not set; session tokens use plain SHA-256. "
        "Set SESSION_HMAC_SECRET in environment for production."
    )
del _raw

@dataclass(frozen=True)
class SessionConfig:
    session_lifetime_minutes: int = 480
    session_cookie_name: str = "admin_sid"
    session_cookie_secure: bool = True
    session_cookie_httponly: bool = True
    session_cookie_samesite: str = "Strict"
    refresh_token_lifetime_days: int = 30

DEFAULT_SESSION_CONFIG = SessionConfig()

class AdminSession(Base):
    __tablename__ = "admin_sessions"
    __table_args__ = (
        Index("ix_admin_sessions_admin_user_id", "admin_user_id"),
        Index("ix_admin_sessions_token_hash", "token_hash"),
        Index("ix_admin_sessions_expires_at", "expires_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_user_id: Mapped[int] = mapped_column(
        ForeignKey("admin_users.id", ondelete="CASCADE")
    )
    token_hash: Mapped[str] = mapped_column(String(255), unique=True)

    ip_address: Mapped[str | None] = mapped_column(String(64))
    user_agent: Mapped[str | None] = mapped_column(String(255))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_activity_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    @staticmethod
    def _as_utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def is_expired(self) -> bool:
        return datetime.now(timezone.utc) > self._as_utc(self.expires_at)

    def refresh_activity(self) -> None:
        self.last_activity_at = datetime.now(timezone.utc)

def generate_session_token() -> str:
    return secrets.token_urlsafe(48)

def hash_session_token(token: str) -> str:
    if _SESSION_HMAC_SECRET:
        return hmac.new(
            _SESSION_HMAC_SECRET, token.encode("utf-8"), hashlib.sha256
        ).hexdigest()
    return hashlib.sha256(token.encode()).hexdigest()

_MAX_SESSIONS_PER_USER = 10

def create_session(
    db: Session,
    admin_user_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
    config: SessionConfig = DEFAULT_SESSION_CONFIG,
) -> tuple[str, AdminSession]:
    existing_count = (
        db.query(AdminSession)
        .filter(AdminSession.admin_user_id == admin_user_id)
        .count()
    )
    if existing_count >= _MAX_SESSIONS_PER_USER:

        oldest = (
            db.query(AdminSession)
            .filter(AdminSession.admin_user_id == admin_user_id)
            .order_by(AdminSession.created_at.asc())
            .limit(existing_count - _MAX_SESSIONS_PER_USER + 1)
            .all()
        )
        for old in oldest:
            db.delete(old)
        db.flush()

    token = generate_session_token()
    token_hash = hash_session_token(token)

    session_lifetime = timedelta(minutes=config.session_lifetime_minutes)
    expires_at = datetime.now(timezone.utc) + session_lifetime

    session_record = AdminSession(
        admin_user_id=admin_user_id,
        token_hash=token_hash,
        ip_address=ip_address,
        user_agent=user_agent,
        expires_at=expires_at,
    )
    db.add(session_record)
    db.commit()
    db.refresh(session_record)

    return token, session_record

def verify_session_token(
    db: Session,
    token: str,
    ip_address: str | None = None,
) -> AdminSession | None:
    token_hash = hash_session_token(token)

    session = db.query(AdminSession).filter_by(token_hash=token_hash).first()
    if not session:
        return None


    if session.is_expired():
        db.delete(session)
        db.commit()
        return None


    if ip_address and session.ip_address and session.ip_address != ip_address:
        logger.warning(
            "Session IP mismatch (blocked): stored=%s, current=%s, user_id=%s",
            session.ip_address,
            ip_address,
            session.admin_user_id,
        )
        db.delete(session)
        db.commit()
        return None


    session.refresh_activity()
    db.commit()

    return session

def revoke_session(db: Session, token: str) -> bool:
    token_hash = hash_session_token(token)
    session = db.query(AdminSession).filter_by(token_hash=token_hash).first()
    if session:
        db.delete(session)
        db.commit()
        return True
    return False

def revoke_all_user_sessions(db: Session, admin_user_id: int) -> int:
    deleted = (
        db.query(AdminSession)
        .filter(AdminSession.admin_user_id == admin_user_id)
        .delete(synchronize_session=False)
    )
    db.commit()
    if deleted:
        logger.info("Revoked %d sessions for admin_user_id=%s", deleted, admin_user_id)
    return deleted

def cleanup_expired_sessions(db: Session) -> int:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    deleted = (
        db.query(AdminSession)
        .filter(AdminSession.expires_at <= now)
        .delete(synchronize_session=False)
    )
    db.commit()
    return deleted
