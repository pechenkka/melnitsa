from __future__ import annotations

import logging
import secrets
import string
from datetime import datetime, timezone
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.admin.sessions import revoke_all_user_sessions
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.admin_role import AdminRole, AdminPermission
from app.security.password_policy import enforce_password_policy
from app.security.passwords import hash_password

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_users"], prefix="/admin/api")

class AdminUserCreate(BaseModel):
    username: str = Field(..., min_length=1, max_length=255)
    full_name: str | None = Field(None, max_length=200)

    password: str | None = Field(None, min_length=12, max_length=128)
    is_active: bool = True
    role_ids: list[int] = Field(default_factory=list)

class AdminUserUpdate(BaseModel):
    full_name: str | None = Field(None, max_length=200)
    is_active: bool | None = None
    password: str | None = Field(None, min_length=12, max_length=128)
    role_ids: list[int] | None = None

class AdminUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    is_active: bool
    is_superuser: bool
    failed_login_attempts: int
    roles: list[dict]
    last_login_at: str | None

_TEMP_PWD_SPECIAL = "!@#$%^&*()_+-=[]{}|;:,.<>?/~"

def _generate_temp_password() -> str:
    required = [
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.digits),
        secrets.choice(_TEMP_PWD_SPECIAL),
    ]
    pool = string.ascii_letters + string.digits + _TEMP_PWD_SPECIAL
    rest = [secrets.choice(pool) for _ in range(8)]
    combined = required + rest

    for i in range(len(combined) - 1, 0, -1):
        j = secrets.randbelow(i + 1)
        combined[i], combined[j] = combined[j], combined[i]
    return "".join(combined)

@router.get("/users")
async def list_admin_users(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        query = db.query(AdminUser)
        total = query.count()

        offset = (page - 1) * per_page
        users = query.offset(offset).limit(per_page).all()

        items = [
            {
                "id": u.id,
                "username": u.username,
                "full_name": u.full_name,
                "is_active": u.is_active,
                "is_superuser": u.is_superuser,
                "totp_enabled": u.totp_enabled,
                "failed_login_attempts": u.failed_login_attempts,
                "last_login_at": (
                    u.last_login_at.isoformat() if u.last_login_at else None
                ),
                "roles": [{"id": r.id, "name": r.name} for r in u.roles],
            }
            for u in users
        ]

        return {
            "ok": True,
            "items": items,
            "pagination": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "pages": (total + per_page - 1) // per_page,
            },
        }

    except Exception:
        logger.exception("Failed to list admin users")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list admin users",
        )

@router.get("/users/{user_id}")
async def get_admin_user(
    request: Request,
    user_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        user = db.query(AdminUser).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin user not found",
            )

        return {
            "ok": True,
            "item": {
                "id": user.id,
                "username": user.username,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "is_superuser": user.is_superuser,
                "totp_enabled": user.totp_enabled,
                "failed_login_attempts": user.failed_login_attempts,
                "last_login_at": (
                    user.last_login_at.isoformat() if user.last_login_at else None
                ),
                "roles": [
                    {"id": r.id, "name": r.name, "permissions": r.permissions}
                    for r in user.roles
                ],
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get admin user")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get admin user",
        )

@router.post("/users")
async def create_admin_user(
    request: Request,
    body: AdminUserCreate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_CREATE)),
) -> dict:
    try:

        existing = (
            db.query(AdminUser)
            .filter(AdminUser.username.ilike(body.username.strip()))
            .first()
        )
        if existing:
            raise HTTPException(
                status_code=status.HTTP_CONFLICT,
                detail="Admin user with this username already exists",
            )


        temp_password: str | None = None
        raw_password = body.password
        if raw_password is None:
            raw_password = _generate_temp_password()
            temp_password = raw_password


        try:
            enforce_password_policy(raw_password)
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail=str(e),
            )


        hashed_pwd, algo = hash_password(raw_password)


        new_user = AdminUser(
            username=body.username.strip(),
            full_name=body.full_name,
            hashed_password=hashed_pwd,
            password_algo=algo,
            is_active=body.is_active,
        )


        if body.role_ids:
            roles = db.query(AdminRole).filter(AdminRole.id.in_(body.role_ids)).all()
            if len(roles) != len(body.role_ids):
                found_ids = {r.id for r in roles}
                missing = [rid for rid in body.role_ids if rid not in found_ids]
                raise HTTPException(
                    status_code=status.HTTP_BAD_REQUEST,
                    detail=f"Role IDs not found: {missing}",
                )
            if not admin_user.is_superuser:
                from app.admin.auth import get_user_permissions

                caller_perms = get_user_permissions(db, admin_user)
                for role in roles:
                    role_perms = {
                        p.strip()
                        for p in (role.permissions or "").split(",")
                        if p.strip()
                    }
                    if not role_perms.issubset(caller_perms):
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail=f"Cannot assign role '{role.name}': insufficient permissions",
                        )
            new_user.roles = roles

        db.add(new_user)
        db.commit()
        db.refresh(new_user)

        logger.info(
            "Admin user created: admin_id=%s by admin_id=%s",
            new_user.id,
            admin_user.id,
        )

        result: dict = {
            "ok": True,
            "item": {
                "id": new_user.id,
                "username": new_user.username,
                "full_name": new_user.full_name,
                "is_active": new_user.is_active,
                "roles": [{"id": r.id, "name": r.name} for r in new_user.roles],
            },
        }
        if temp_password is not None:
            result["temp_password"] = temp_password
        return result

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create admin user")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create admin user",
        )

@router.put("/users/{user_id}")
async def update_admin_user(
    request: Request,
    user_id: int,
    body: AdminUserUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_UPDATE)),
) -> dict:
    try:
        user = db.query(AdminUser).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin user not found",
            )


        if body.is_active is False and user.id == admin_user.id:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail="Cannot deactivate your own account",
            )


        if user.is_superuser and not admin_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only superusers can modify superuser accounts",
            )

        needs_session_revoke = False


        if body.is_active is not None:
            if not body.is_active and user.is_active:
                needs_session_revoke = True
            user.is_active = body.is_active
        if body.full_name is not None:
            user.full_name = body.full_name
        if body.password:
            try:
                enforce_password_policy(body.password)
            except ValueError as e:
                raise HTTPException(
                    status_code=status.HTTP_BAD_REQUEST,
                    detail=str(e),
                )
            hashed_pwd, algo = hash_password(body.password)
            user.hashed_password = hashed_pwd
            user.password_algo = algo
            user.password_changed_at = datetime.now(timezone.utc)
            user.failed_login_attempts = 0
            needs_session_revoke = True


        if body.role_ids is not None:
            roles = (
                db.query(AdminRole).filter(AdminRole.id.in_(body.role_ids)).all()
                if body.role_ids
                else []
            )
            if body.role_ids and len(roles) != len(body.role_ids):
                found_ids = {r.id for r in roles}
                missing = [rid for rid in body.role_ids if rid not in found_ids]
                raise HTTPException(
                    status_code=status.HTTP_BAD_REQUEST,
                    detail=f"Role IDs not found: {missing}",
                )
            if not admin_user.is_superuser:
                from app.admin.auth import get_user_permissions

                caller_perms = get_user_permissions(db, admin_user)
                for role in roles:
                    role_perms = {
                        p.strip()
                        for p in (role.permissions or "").split(",")
                        if p.strip()
                    }
                    if not role_perms.issubset(caller_perms):
                        raise HTTPException(
                            status_code=status.HTTP_403_FORBIDDEN,
                            detail=f"Cannot assign role '{role.name}': insufficient permissions",
                        )
            user.roles = roles
            needs_session_revoke = True

        db.commit()
        db.refresh(user)


        if needs_session_revoke:
            revoke_all_user_sessions(db, user.id)

        logger.info(
            "Admin user updated: admin_id=%s by admin_id=%s",
            user.id,
            admin_user.id,
        )

        return {
            "ok": True,
            "item": {
                "id": user.id,
                "username": user.username,
                "full_name": user.full_name,
                "is_active": user.is_active,
                "roles": [{"id": r.id, "name": r.name} for r in user.roles],
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update admin user")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update admin user",
        )

@router.delete("/users/{user_id}")
async def delete_admin_user(
    request: Request,
    user_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_DELETE)),
) -> dict:
    try:
        user = db.query(AdminUser).filter_by(id=user_id).first()
        if not user:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin user not found",
            )


        if user.id == admin_user.id:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail="Cannot delete your own account",
            )


        if user.is_superuser and not admin_user.is_superuser:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only superusers can delete superuser accounts",
            )


        user.is_active = False
        db.commit()


        revoke_all_user_sessions(db, user.id)

        logger.info(
            "Admin user deactivated: admin_id=%s by admin_id=%s",
            user_id,
            admin_user.id,
        )

        return {"ok": True, "message": f"User (id={user_id}) deactivated"}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete admin user")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete admin user",
        )
