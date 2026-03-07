from __future__ import annotations

import logging
from collections.abc import Iterator
import contextvars
from contextlib import contextmanager

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

admin_id_ctx_var: contextvars.ContextVar[int | None] = contextvars.ContextVar(
    "admin_id",
    default=None,
)

def get_current_admin_id() -> int | None:
    return admin_id_ctx_var.get()

@contextmanager
def admin_audit_context(admin_id: int | None) -> Iterator[None]:
    token = admin_id_ctx_var.set(admin_id)
    try:
        yield
    finally:
        admin_id_ctx_var.reset(token)

def _resolve_admin_id_from_session(request: Request) -> int | None:
    if not request.url.path.startswith("/admin/"):
        return None

    engine = getattr(request.app.state, "db_engine", None)
    if not engine:
        return None

    from app.admin.sessions import (
        DEFAULT_SESSION_CONFIG,
        hash_session_token,
        AdminSession,
    )
    from app.db.models.admin_user import AdminUser
    from sqlalchemy.orm import Session as DbSession

    cookie_name = DEFAULT_SESSION_CONFIG.session_cookie_name
    token = request.cookies.get(cookie_name)
    if not token:
        return None

    try:
        db = DbSession(engine)
        try:
            token_hash = hash_session_token(token)
            session = db.query(AdminSession).filter_by(token_hash=token_hash).first()
            if not session or session.is_expired():
                return None
            user = (
                db.query(AdminUser)
                .filter_by(id=session.admin_user_id, is_active=True)
                .first()
            )
            if not user:
                return None
            return user.id
        finally:
            db.close()
    except Exception:
        logger.debug("Failed to resolve admin_id for audit", exc_info=True)
        return None

class AdminAuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        admin_id = _resolve_admin_id_from_session(request)
        request.state.admin_id = admin_id
        token = admin_id_ctx_var.set(admin_id)
        try:
            response = await call_next(request)
        finally:
            admin_id_ctx_var.reset(token)
        return response

async def get_current_admin_user(
    request: Request,
):
    from app.admin.auth import AdminAuthError, get_admin_session_from_request
    from app.db.transaction import TransactionManager

    transaction_manager: TransactionManager | None = getattr(
        request.app.state, "transaction_manager", None
    )
    if not transaction_manager:
        raise AdminAuthError("Database not configured")

    with transaction_manager.session_scope() as db:
        admin_user = get_admin_session_from_request(request, db)
        if admin_user is None:
            raise AdminAuthError()
        _ = admin_user.roles

        db.expunge(admin_user)
        return admin_user
