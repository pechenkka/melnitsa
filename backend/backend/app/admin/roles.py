from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.admin.auth import require_permission
from app.api.dependencies import get_session
from app.db.models.admin_user import AdminUser
from app.db.models.admin_role import AdminRole, AdminPermission

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

router = APIRouter(tags=["admin_roles"], prefix="/admin/api")

class AdminRoleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    permissions: str = Field(..., description="CSV of permission codes")

class AdminRoleUpdate(BaseModel):
    description: str | None = None
    permissions: str | None = None

class AdminRoleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    permissions: str
    is_builtin: bool
    user_count: int

@router.get("/roles")
async def list_admin_roles(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        query = db.query(AdminRole)
        total = query.count()

        offset = (page - 1) * per_page
        roles = query.offset(offset).limit(per_page).all()

        items = [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "permissions": r.permissions or "",
                "is_builtin": r.is_builtin,
                "user_count": len(r.users) if hasattr(r, "users") else 0,
            }
            for r in roles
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
        logger.exception("Failed to list admin roles")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list admin roles",
        )

@router.get("/roles/{role_id}")
async def get_admin_role(
    request: Request,
    role_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        role = db.query(AdminRole).filter_by(id=role_id).first()
        if not role:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin role not found",
            )


        perms = role.permissions.split(",") if role.permissions else []

        return {
            "ok": True,
            "item": {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "permissions": perms,
                "permissions_csv": role.permissions,
                "is_builtin": role.is_builtin,
                "user_count": len(role.users) if hasattr(role, "users") else 0,
                "users": [
                    {"id": u.id, "email": u.email}
                    for u in (role.users if hasattr(role, "users") else [])
                ],
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to get admin role")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to get admin role",
        )

@router.post("/roles")
async def create_admin_role(
    request: Request,
    body: AdminRoleCreate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_CREATE)),
) -> dict:
    try:

        existing = db.query(AdminRole).filter_by(name=body.name).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_CONFLICT,
                detail="Role with this name already exists",
            )


        perms_list = [p.strip() for p in body.permissions.split(",") if p.strip()]
        if not perms_list:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail="At least one permission is required",
            )
        valid_perms = set(AdminPermission.ALL_PERMISSIONS)
        invalid = [p for p in perms_list if p not in valid_perms]
        if invalid:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail=f"Invalid permissions: {', '.join(invalid)}",
            )

        cleaned_permissions = ",".join(perms_list)


        new_role = AdminRole(
            name=body.name,
            description=body.description,
            permissions=cleaned_permissions,
            is_builtin=False,
        )

        db.add(new_role)
        db.commit()
        db.refresh(new_role)

        logger.info(
            "Admin role created: %s by admin_id=%s",
            new_role.name,
            admin_user.id,
        )

        return {
            "ok": True,
            "item": {
                "id": new_role.id,
                "name": new_role.name,
                "description": new_role.description,
                "permissions": perms_list,
                "is_builtin": new_role.is_builtin,
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to create admin role")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create admin role",
        )

@router.put("/roles/{role_id}")
async def update_admin_role(
    request: Request,
    role_id: int,
    body: AdminRoleUpdate,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_UPDATE)),
) -> dict:
    try:
        role = db.query(AdminRole).filter_by(id=role_id).first()
        if not role:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin role not found",
            )


        if role.is_builtin:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail="Cannot modify built-in roles",
            )


        if body.description is not None:
            role.description = body.description
        if body.permissions:
            perms_list = [p.strip() for p in body.permissions.split(",") if p.strip()]
            if not perms_list:
                raise HTTPException(
                    status_code=status.HTTP_BAD_REQUEST,
                    detail="At least one permission is required",
                )
            valid_perms = set(AdminPermission.ALL_PERMISSIONS)
            invalid = [p for p in perms_list if p not in valid_perms]
            if invalid:
                raise HTTPException(
                    status_code=status.HTTP_BAD_REQUEST,
                    detail=f"Invalid permissions: {', '.join(invalid)}",
                )
            role.permissions = ",".join(perms_list)

        db.commit()
        db.refresh(role)

        logger.info(
            "Admin role updated: %s by admin_id=%s",
            role.name,
            admin_user.id,
        )

        return {
            "ok": True,
            "item": {
                "id": role.id,
                "name": role.name,
                "description": role.description,
                "permissions": (
                    (role.permissions or "").split(",") if role.permissions else []
                ),
                "is_builtin": role.is_builtin,
            },
        }

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to update admin role")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update admin role",
        )

@router.delete("/roles/{role_id}")
async def delete_admin_role(
    request: Request,
    role_id: int,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_DELETE)),
) -> dict:
    try:
        role = db.query(AdminRole).filter_by(id=role_id).first()
        if not role:
            raise HTTPException(
                status_code=status.HTTP_NOT_FOUND,
                detail="Admin role not found",
            )


        if role.is_builtin:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail="Cannot delete built-in roles",
            )


        user_count = len(role.users) if hasattr(role, "users") else 0
        if user_count > 0:
            raise HTTPException(
                status_code=status.HTTP_BAD_REQUEST,
                detail=f"Cannot delete role assigned to {user_count} users",
            )

        role_name = role.name
        db.delete(role)
        db.commit()

        logger.info(
            "Admin role deleted: %s by admin_id=%s",
            role_name,
            admin_user.id,
        )

        return {"ok": True, "message": f"Role {role_name} deleted"}

    except HTTPException:
        raise
    except Exception:
        logger.exception("Failed to delete admin role")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete admin role",
        )

@router.get("/permissions/list")
async def list_available_permissions(
    request: Request,
    db: Session = Depends(get_session),
    admin_user: AdminUser = Depends(require_permission(AdminPermission.ADMIN_READ)),
) -> dict:
    try:
        return {
            "ok": True,
            "permissions": AdminPermission.ALL_PERMISSIONS,
        }

    except Exception:
        logger.exception("Failed to list permissions")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to list permissions",
        )
