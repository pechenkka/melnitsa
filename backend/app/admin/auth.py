from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone, timedelta
from typing import Awaitable, Callable, cast

from sqlalchemy.orm import Session
from fastapi import Depends, HTTPException, Request, status

from app.db.models.admin_user import AdminUser
from app.db.models.admin_role import AdminRole, AdminPermission
from app.admin.sessions import (
    verify_session_token,
    create_session as db_create_session,
)
from app.security.passwords import hash_password, verify_password
from app.settings import AppSettings
from app.api.dependencies import get_session
from app.security.real_ip import get_client_ip
from app.cache.redis import get_redis_client

logger = logging.getLogger(__name__)

_DUMMY_HASH, _ = hash_password(secrets.token_urlsafe(32))

class AdminAuthError(HTTPException):
    def __init__(
        self,
        detail: str = "Not authenticated",
        status_code: int = status.HTTP_401_UNAUTHORIZED,
    ):
        super().__init__(status_code=status_code, detail=detail)

class PermissionDenied(HTTPException):
    def __init__(self, detail: str = "Permission denied"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

def get_admin_session_from_request(
    request: Request,
    db: Session,
    config=None,
) -> AdminUser | None:
    if config is None:
        from app.admin.sessions import DEFAULT_SESSION_CONFIG

        config = DEFAULT_SESSION_CONFIG

    cookie_name = config.session_cookie_name
    token = request.cookies.get(cookie_name)

    if not token:
        return None


    ip_address = get_client_ip(request)
    session_record = verify_session_token(db, token, ip_address=ip_address)

    if not session_record:
        return None


    admin_user = db.query(AdminUser).filter_by(id=session_record.admin_user_id).first()

    if not admin_user or not admin_user.is_active:
        return None

    return admin_user

async def login_admin_user(
    db: Session,
    settings: AppSettings,
    username: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
    totp_code: str | None = None,
) -> tuple[AdminUser, str] | str | None:
    if ip_address:
        client = (
            get_redis_client(settings.redis_url, socket_timeout=1.0)
            if settings.redis_url
            else None
        )
        if client:
            key = f"admin:login_attempts:{ip_address}"
            try:
                attempt_count = cast(int, client.incr(key))
                if attempt_count == 1:
                    client.expire(key, 60)
                if attempt_count > 5:
                    logger.warning("Login rate limited for IP %s", ip_address)
                    return None
            except Exception as e:

                logger.error("Redis rate limit check failed (blocking request): %s", e)
                return None


    admin_user = (
        db.query(AdminUser).filter(AdminUser.username.ilike(username.strip())).first()
    )

    if not admin_user:

        verify_password(password, _DUMMY_HASH)
        logger.warning("Non-existent admin user login attempt")
        return None

    if not admin_user.is_active:

        if (
            admin_user.failed_login_attempts >= 5
            and admin_user.locked_at
            and (datetime.now(timezone.utc) - (
                admin_user.locked_at.replace(tzinfo=timezone.utc)
                if admin_user.locked_at.tzinfo is None
                else admin_user.locked_at
            ))
            > timedelta(minutes=15)
        ):
            admin_user.is_active = True
            admin_user.failed_login_attempts = 0
            admin_user.locked_at = None
            db.commit()
            logger.info(
                "Admin account auto-unlocked after lockout period, admin_id=%s",
                admin_user.id,
            )
        else:
            logger.warning("Login attempt for inactive admin_id=%s", admin_user.id)
            return None


    if ip_address:
        client = (
            get_redis_client(settings.redis_url, socket_timeout=1.0)
            if settings.redis_url
            else None
        )
        if client:
            account_key = f"admin:login_attempts:account:{admin_user.id}"
            try:
                acct_count = cast(int, client.incr(account_key))
                if acct_count == 1:
                    client.expire(account_key, 60)
                if acct_count > 10:
                    logger.warning(
                        "Login rate limited for account admin_id=%s", admin_user.id
                    )
                    return None
            except Exception:
                return None


    if not verify_password(password, admin_user.hashed_password):
        admin_user.failed_login_attempts = (admin_user.failed_login_attempts or 0) + 1


        if admin_user.failed_login_attempts >= 5:
            admin_user.is_active = False
            admin_user.locked_at = datetime.now(timezone.utc)
            logger.critical(
                "Admin account locked (auto-unlocks in 15 min), admin_id=%s",
                admin_user.id,
            )

        db.commit()
        logger.warning("Failed login for admin_id=%s", admin_user.id)
        return None


    if admin_user.totp_enabled and admin_user.totp_secret:
        from app.security.totp import verify_totp_token as _verify_totp

        if not totp_code:
            return "totp_required"

        if not _verify_totp(admin_user.totp_secret, totp_code):
            logger.warning("Invalid TOTP code for admin_id=%s", admin_user.id)
            return "totp_invalid"


    admin_user.failed_login_attempts = 0
    admin_user.locked_at = None
    admin_user.last_login_at = datetime.now(timezone.utc)


    from app.security.passwords import needs_rehash

    if needs_rehash(admin_user.hashed_password):
        from app.security.passwords import hash_password

        new_hash, new_algo = hash_password(password)
        admin_user.hashed_password = new_hash
        admin_user.password_algo = new_algo
        admin_user.password_changed_at = datetime.now(timezone.utc)

    db.commit()

    token, _ = db_create_session(
        db,
        admin_user.id,
        ip_address=ip_address,
        user_agent=user_agent,
    )

    logger.info("Admin login successful: admin_id=%s", admin_user.id)
    return admin_user, token

def get_user_permissions(db: Session, admin_user: AdminUser) -> set[str]:
    if admin_user.is_superuser:
        return set(AdminPermission.ALL_PERMISSIONS)

    permissions: set[str] = set()


    roles = (
        db.query(AdminRole)
        .where(AdminRole.id.in_([r.id for r in admin_user.roles]))
        .all()
    )

    for role in roles:
        if role.permissions:
            permissions.update(
                p.strip() for p in role.permissions.split(",") if p.strip()
            )

    return permissions

def has_permission(
    db: Session,
    admin_user: AdminUser,
    permission: str,
) -> bool:
    permissions = get_user_permissions(db, admin_user)
    return permission in permissions

async def _get_current_admin_impl(
    request: Request,
    db: Session = Depends(get_session),
) -> AdminUser:
    admin_user = get_admin_session_from_request(request, db)
    if admin_user is None:
        raise AdminAuthError()

    _ = admin_user.roles
    return admin_user

async def _get_admin_optional_impl(
    request: Request,
    db: Session = Depends(get_session),
) -> AdminUser | None:
    admin_user = get_admin_session_from_request(request, db)
    if admin_user:
        _ = admin_user.roles
    return admin_user


async def get_current_admin(
    admin_user: AdminUser = Depends(_get_current_admin_impl),
) -> AdminUser:
    return admin_user

async def get_admin_optional(
    admin_user: AdminUser | None = Depends(_get_admin_optional_impl),
) -> AdminUser | None:
    return admin_user

def require_permission(
    permission: str,
) -> Callable[[AdminUser, Session], Awaitable[AdminUser]]:
    async def _require(
        admin_user: AdminUser = Depends(get_current_admin),
        db: Session = Depends(get_session),
    ) -> AdminUser:
        if not has_permission(db, admin_user, permission):
            raise PermissionDenied(f"Permission required: {permission}")
        return admin_user

    return _require
